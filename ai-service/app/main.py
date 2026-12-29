import os
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from starlette.concurrency import run_in_threadpool

from app.recommendation import LegacyResult, RecommendationResult, RecommendationSnapshot
from app.adaptation import PreferenceState
from app.conversation import ContextRequest, ContextProposal, propose_context
from app.plan_api import PlanRequest, PlanResponse, propose
from app.snapshot import Receipt, Snapshot, WireModel
from app.workflow import FeedbackCommand, recommend as recommend_workflow, run_workflow
from uuid import UUID


MAX_RECOMMENDATION_BYTES = 8 * 1024 * 1024
RECOMMENDATION_REQUEST = TypeAdapter(RecommendationSnapshot | Snapshot)


class Health(BaseModel):
    status: Literal["up"] = "up"


class Error(BaseModel):
    detail: str


Weight = Annotated[int, Field(strict=True, ge=-5, le=5)]


class LearningRequest(WireModel):
    weights: dict[UUID, Weight] = Field(max_length=500)
    selected: frozenset[UUID] = Field(min_length=1, max_length=100)
    known: frozenset[UUID] = Field(min_length=1, max_length=500)
    event: Literal["ACCEPT", "REJECT", "CORRECT"]
    correction: UUID | None = None


class LearningResult(WireModel):
    weights: dict[UUID, Weight]


def create_app() -> FastAPI:
    token = os.environ.get("COGNITIVE_SERVICE_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("COGNITIVE_SERVICE_TOKEN must contain at least 32 characters")
    expected_token = token.encode()

    app = FastAPI(title="PLATERA Cognitive Service", version="0.3.0",
                  docs_url=None, redoc_url=None, openapi_url=None)
    token_header = APIKeyHeader(name="X-Service-Token", scheme_name="ServiceToken", auto_error=False)

    def authorized(service_token: str | None) -> bool:
        return service_token is not None and compare_digest(service_token.encode(), expected_token)

    def require_service_token(service_token: Annotated[str | None, Depends(token_header)]) -> None:
        if not authorized(service_token):
            raise HTTPException(status_code=401, detail="Unauthorized")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "Invalid snapshot"})

    @app.get("/health/live", response_model=Health)
    def live() -> Health:
        return Health()

    @app.get("/internal/v1/health", response_model=Health, responses={401: {"model": Error}},
             dependencies=[Depends(require_service_token)])
    def internal_health() -> Health:
        return Health()

    @app.post("/internal/v1/snapshots/validate", response_model=Receipt,
              responses={401: {"model": Error}, 422: {"model": Error}},
              dependencies=[Depends(require_service_token)])
    def validate_snapshot(snapshot: Snapshot) -> Receipt:
        return Receipt(recipes=len(snapshot.recipes), listings=len(snapshot.listings),
                       ingredients=len(snapshot.ingredients), substitutions=len(snapshot.substitutions))

    @app.post("/internal/v1/recommendations",
              responses={401: {"model": Error}, 413: {"model": Error}, 422: {"model": Error}},
              response_model_exclude_none=True, dependencies=[Depends(require_service_token)])
    async def recommend(request: Request) -> RecommendationResult | LegacyResult:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_RECOMMENDATION_BYTES:
                raise HTTPException(status_code=413, detail="Snapshot exceeds request limits")
            body.extend(chunk)
        try:
            snapshot = RECOMMENDATION_REQUEST.validate_json(body)
        except ValidationError:
            raise HTTPException(status_code=422, detail="Invalid snapshot") from None
        try:
            return await run_in_threadpool(recommend_workflow, snapshot)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid snapshot") from None

    @app.post("/internal/v1/meal-plan-workflow", response_model=PlanResponse,
              responses={401: {"model": Error}, 413: {"model": Error}, 422: {"model": Error}},
              dependencies=[Depends(require_service_token)])
    async def propose_plan(request: Request) -> PlanResponse:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_RECOMMENDATION_BYTES:
                raise HTTPException(status_code=413, detail="Snapshot exceeds request limits")
            body.extend(chunk)
        try:
            snapshot = PlanRequest.model_validate_json(body)
            return await run_in_threadpool(propose, snapshot)
        except (ValidationError, ValueError):
            raise HTTPException(status_code=422, detail="Invalid planning snapshot") from None

    @app.post("/internal/v1/ingredient-recognitions", status_code=503, responses={401: {}})
    def recognition_gate(service_token: Annotated[str | None, Depends(token_header)]) -> JSONResponse:
        # The frozen CNN candidate is withheld pending the signed held-out acceptance.
        # With no body parameter, the disabled provider does not read any image bytes.
        if authorized(service_token):
            status, title, code, detail = 503, "Service Unavailable", "RECOGNITION_UNAVAILABLE", "Enter the ingredient manually."
        else:
            status, title, code, detail = 401, "Unauthorized", "UNAUTHENTICATED", "Authentication is required."
        return JSONResponse(status_code=status, media_type="application/problem+json", content={
            "type": "about:blank", "status": status, "title": title, "code": code, "detail": detail,
        })

    @app.post("/internal/v1/cognitive-preferences/learn", responses={401: {"model": Error}, 422: {"model": Error}},
              dependencies=[Depends(require_service_token)])
    def update_preferences(request: LearningRequest) -> LearningResult:
        try:
            outcome, _ = run_workflow(FeedbackCommand(PreferenceState(tuple(request.weights.items())),
                request.event, request.selected, request.known, True, request.correction))
            return LearningResult(weights=dict(outcome.weights))
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid feedback inputs") from None

    @app.post('/internal/v1/conversations/propose', response_model=ContextProposal,
              responses={401: {'model': Error}, 422: {'model': Error}},
              dependencies=[Depends(require_service_token)])
    def context_proposal(request: ContextRequest) -> ContextProposal:
        try:
            return propose_context(request)
        except ValueError:
            raise HTTPException(status_code=422, detail='Invalid context snapshot') from None

    return app

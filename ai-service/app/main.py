import os
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel

from app.snapshot import Receipt, Snapshot


class Health(BaseModel):
    status: Literal["up"] = "up"


class Error(BaseModel):
    detail: str


def create_app() -> FastAPI:
    token = os.environ.get("COGNITIVE_SERVICE_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("COGNITIVE_SERVICE_TOKEN must contain at least 32 characters")
    expected_token = token.encode()

    app = FastAPI(title="PLATERA Cognitive Service", version="0.2.0",
                  docs_url=None, redoc_url=None, openapi_url=None)
    token_header = APIKeyHeader(name="X-Service-Token", scheme_name="ServiceToken", auto_error=False)

    def require_service_token(service_token: Annotated[str | None, Depends(token_header)]) -> None:
        if service_token is None or not compare_digest(service_token.encode(), expected_token):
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

    return app

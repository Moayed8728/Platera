import os
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["up"] = "up"


class Error(BaseModel):
    detail: str


def create_app() -> FastAPI:
    token = os.environ.get("COGNITIVE_SERVICE_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("COGNITIVE_SERVICE_TOKEN must contain at least 32 characters")
    expected_token = token.encode()

    app = FastAPI(title="PLATERA Cognitive Service", version="0.1.0",
                  docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health/live", response_model=Health)
    def live() -> Health:
        return Health()

    @app.get("/internal/v1/health", response_model=Health, responses={401: {"model": Error}})
    def internal_health(
        service_token: Annotated[str | None, Header(alias="X-Service-Token")] = None,
    ) -> Health:
        if service_token is None or not compare_digest(service_token.encode(), expected_token):
            raise HTTPException(status_code=401, detail="Unauthorized")
        return Health()

    return app

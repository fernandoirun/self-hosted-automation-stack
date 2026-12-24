"""HTTP face of the rules. Only n8n can reach it, and it asks for a token anyway."""

from __future__ import annotations

import hmac
import os
import time
from collections import deque
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from . import rules


class EnquiryIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(default="", max_length=500)
    email: str = Field(default="", max_length=500)
    message: str = Field(default="", max_length=20_000)
    language: str = Field(default="en", max_length=5)
    website: str = Field(default="", max_length=500)


class ModelDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=80)
    email: str = Field(max_length=254)
    language: Literal["en", "es"]
    output: str = Field(max_length=20_000)


class DraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    author: rules.Author
    enquiry_email: str = Field(max_length=254)
    to: str = Field(max_length=254)
    subject: str = Field(max_length=500)
    body: str = Field(max_length=20_000)


def read_token() -> str:
    token = Path(os.environ["POLICY_TOKEN_FILE"]).read_text(encoding="utf-8").strip()
    if len(token) < 32:
        raise RuntimeError("POLICY_TOKEN_FILE must hold at least 32 characters")
    return token


def create_app(token: str) -> FastAPI:
    app = FastAPI(title="policy", docs_url=None, redoc_url=None, openapi_url=None)
    config = rules.load_rules()
    registry = CollectorRegistry()
    enquiries = Counter("policy_enquiries_total", "Enquiries read", ["result", "category"], registry=registry)
    drafts = Counter("policy_drafts_total", "Drafts checked", ["author", "result"], registry=registry)
    refusals = Counter("policy_refusals_total", "Why a draft was refused", ["author", "reason"], registry=registry)
    recent: deque[float] = deque()

    def authorised(authorization: Annotated[str, Header()] = "") -> None:
        if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            raise HTTPException(status_code=401, detail="missing or wrong token")

    def within_limit() -> None:
        now = time.monotonic()
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= config["limits"]["requests_per_minute"]:
            raise HTTPException(status_code=429, detail="too many enquiries, try again in a minute")
        recent.append(now)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    @app.post("/v1/enquiries", dependencies=[Depends(authorised), Depends(within_limit)])
    def enquiry(data: EnquiryIn) -> dict[str, Any]:
        result = rules.read_enquiry(data.model_dump(), config)
        enquiries.labels("accepted" if result.accepted else f"rejected_{result.reason}", result.category).inc()
        return {
            "accepted": result.accepted,
            "reason": result.reason,
            "name": result.name,
            "email": result.email,
            "message": result.message,
            "language": result.language,
            "category": result.category,
            "flags": result.flags,
            "default_reply": {"subject": result.subject, "body": result.body},
            "model_request": rules.model_request(result.message, result.language, config) if result.accepted else None,
        }

    def count(author: str, reasons: list[str]) -> None:
        # A model that is switched off must not look like a model that breaks the rules.
        result = "absent" if reasons == ["no_answer"] else "refused" if reasons else "allowed"
        drafts.labels(author, result).inc()
        for reason in reasons:
            refusals.labels(author, reason).inc()

    @app.post("/v1/drafts/from-model", dependencies=[Depends(authorised)])
    def from_model(data: ModelDraftIn) -> dict[str, Any]:
        subject, body, reasons = rules.draft_from_model(**data.model_dump(), rules=config)
        count("model", reasons)
        return {"allowed": not reasons, "reasons": reasons, "subject": subject, "body": body}

    @app.post("/v1/drafts/check", dependencies=[Depends(authorised)])
    def draft(data: DraftIn) -> dict[str, Any]:
        reasons = rules.check_draft(**data.model_dump(), rules=config)
        count(data.author, reasons)
        return {"allowed": not reasons, "reasons": reasons}

    return app


def app() -> FastAPI:
    return create_app(read_token())

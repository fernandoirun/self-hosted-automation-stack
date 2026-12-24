"""HTTP face of the rules. Only n8n can reach it, and it asks for a token anyway."""

from __future__ import annotations

import hmac
import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from . import rules


class ModelDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=80)
    email: str = Field(max_length=254)
    language: Literal["en", "es"]
    category: str = Field(max_length=40)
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
    recent: deque[tuple[float, str]] = deque()
    turn = threading.Lock()

    def authorised(authorization: Annotated[str, Header()] = "") -> None:
        if not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            raise HTTPException(status_code=401, detail="missing or wrong token")

    def take_a_turn(address: str) -> None:
        limits, now = config["limits"], time.monotonic()
        with turn:
            while recent and now - recent[0][0] > 60:
                recent.popleft()
            from_here = sum(1 for _, who in recent if who == address)
            if from_here >= limits["requests_per_minute_per_address"] or len(recent) >= limits["requests_per_minute"]:
                raise HTTPException(status_code=429, detail="too many enquiries, try again in a minute")
            recent.append((now, address))

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    @app.post("/v1/enquiries", dependencies=[Depends(authorised)])
    def enquiry(data: dict[str, Any]) -> dict[str, Any]:
        take_a_turn(str(data.get("client", "")))
        result = rules.read_enquiry(data, config)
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
        # Nor must one that was never going to be used for this message.
        result = {"no_answer": "absent", "delicate": "not_wanted"}.get(reasons[0], "refused") if reasons else "allowed"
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

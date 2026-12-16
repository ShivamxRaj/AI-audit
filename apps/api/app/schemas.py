"""Pydantic schemas matching packages/schema/*.schema.json (v1)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: Literal["analyst", "manager", "admin"]


class CreateUserRequest(BaseModel):
    email: str
    name: str
    role: Literal["analyst", "manager", "admin"]
    password: str = Field(min_length=8)


class CreateAgentKeyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class RunStepIn(BaseModel):
    seq: int = Field(ge=1)
    type: str = Field(min_length=1)
    name: str = Field(min_length=1)
    detail: str


class RunEvidenceIn(BaseModel):
    claim: str = Field(min_length=1)
    source_ref: str = Field(min_length=1)


class RunIngestRequest(BaseModel):
    schema_version: Literal[1]
    run_id: str = Field(min_length=1)
    agent_id: str = Field(min_length=1)
    agent_version: str = Field(min_length=1)
    case_id: str | None = None
    started_at: str
    ended_at: str
    status: Literal["ok", "error", "timeout"]
    predicted_label: Literal["attack", "benign", "unknown"]
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    steps: list[RunStepIn]
    evidence: list[RunEvidenceIn]


class FeedbackRequest(BaseModel):
    verdict: Literal["right", "wrong"]
    comment: str | None = Field(default=None, max_length=2000)

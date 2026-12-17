"""Public response contracts. Test flags use literal values to prevent accidental promotion."""
from typing import Literal
from pydantic import BaseModel, ConfigDict

Status = Literal["pending","simulated","sandbox_verified","declined","failed","expired","cancelled"]
ReviewState = Literal["needs_review","approved","rejected"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Event(Model):
    at: str
    status: Status


class NameClaims(Model):
    given_name: str
    family_name: str


class IdentityClaims(NameClaims):
    birth_date: str


class AgeClaims(Model):
    age_over_18: Literal[True]


class Evidence(Model):
    claims: IdentityClaims | NameClaims | AgeClaims | None
    available_until: str
    source: Literal["simulator","eudi_sandbox"]
    test_only: Literal[True]


class Session(Model):
    id: str
    reference: str
    provider: Literal["simulator","eudi_sandbox"]
    type: Literal["identity","age_over_18","pid_name"]
    status: Status
    created_at: str
    updated_at: str
    expires_at: str
    events: list[Event]
    required_claims: list[str]
    test_only: Literal[True]
    verification_url: str | None
    result: Evidence | None
    review_decision: ReviewState | None = None


class Page(Model):
    items: list[Session]
    total: int


class Review(Model):
    test_only: Literal[True]
    revision: int
    history: list[dict[str,str]]
    latest: dict[str,str] | None
    decision: ReviewState
    screening: Literal["not_run","running","error","candidate","no_hit"]
    screening_enabled: bool
    evidence_available: bool
    flagged: bool

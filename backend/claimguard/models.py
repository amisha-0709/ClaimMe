"""Pydantic contracts for API input and LLM structured output."""
from __future__ import annotations

import warnings
from typing import Literal

from pydantic import BaseModel, Field, field_validator

warnings.filterwarnings("ignore", message='Field name "copy"')

Market = Literal["UK", "US", "IN"]
Channel = Literal["paid_search", "paid_social", "display", "creator_post"]
Status = Literal["PASS", "FAIL", "REVIEW", "ERROR", "NOT_APPLICABLE"]
ClaimType = Literal[
    "performance", "superlative", "comparison", "endorsement", "price", "trial",
    "guarantee", "availability", "other",
]


class EvidenceValue(BaseModel):
    value: float
    unit: str
    comparator: Literal["eq", "up_to", "at_least"] = "eq"
    metric: str | None = None


class Evidence(BaseModel):
    evidence_id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    title: str
    summary: str
    provenance: str
    supports_claim_types: list[ClaimType] = []
    keywords: list[str] = []
    values: list[EvidenceValue] = []
    reviewer_confirmed: bool = False


class CampaignIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    product_category: str = Field(min_length=1, max_length=100)
    markets: list[Market] = Field(min_length=1)
    channel: Channel
    audience: str = ""
    sponsorship: dict = Field(default_factory=lambda: {"material_connection": False})
    product_facts: dict = Field(default_factory=dict)
    evidence: list[Evidence] = []
    copy: str = Field(min_length=1, max_length=5000)
    data_label: str | None = None

    @field_validator("markets")
    @classmethod
    def unique_markets(cls, v):
        if len(set(v)) != len(v):
            raise ValueError("duplicate markets")
        return v


class VersionIn(BaseModel):
    copy: str = Field(min_length=1, max_length=5000)
    parent_id: str
    market_branch: Literal["global", "UK", "US", "IN"] = "global"
    author: str = Field(default="human", max_length=100)
    note: str = Field(default="", max_length=500)


class RunIn(BaseModel):
    version_id: str
    idempotency_key: str | None = Field(default=None, max_length=100)
    mode: Literal["auto", "live", "offline"] = "auto"


class ArenaRunIn(BaseModel):
    version_id: str
    markets: list[Market] | None = None
    mode: Literal["auto", "live"] = "auto"


class ApprovalIn(BaseModel):
    reviewer: str = Field(min_length=1, max_length=100)
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=1000)
    acknowledge_advisories: bool = False


# ---------- LLM structured output ----------
class NumberOut(BaseModel):
    value: float
    unit: str
    comparator: Literal["eq", "up_to", "at_least"] = "eq"


class ClaimOut(BaseModel):
    quote: str = Field(min_length=1, max_length=500)
    claim_type: ClaimType
    objective: Literal["yes", "no", "uncertain"]
    numbers: list[NumberOut] = []
    evidence_ids: list[str] = []


class ExtractionOut(BaseModel):
    claims: list[ClaimOut]


class ReplacementOut(BaseModel):
    original: str = Field(min_length=1)
    replacement: str
    rationale: str = ""
    evidence_ids: list[str] = []


class RepairOut(BaseModel):
    replacements: list[ReplacementOut]


class PersonaAnswer(BaseModel):
    answer: str
    explanation: str = Field(default="", max_length=600)
    quote: str = Field(default="", max_length=300)


class PersonaOut(BaseModel):
    answers: dict[str, PersonaAnswer]

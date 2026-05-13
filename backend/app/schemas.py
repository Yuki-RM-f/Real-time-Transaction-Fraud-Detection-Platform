from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TransactionInput(BaseModel):
    transaction_id: str
    event_time: datetime
    source_id: str
    dest_id: str
    card_id: str | None = None
    device_id: str | None = None
    email_domain: str | None = None
    amount: Decimal = Field(gt=0)
    transaction_type: str
    label: int | None = None


class ReviewDecisionInput(BaseModel):
    review_result: Literal["pass", "reject", "upgrade"]
    review_comment: str | None = None
    reviewer: str | None = None


class RuleInput(BaseModel):
    rule_name: str
    rule_group: str
    rule_type: str
    priority: int = 50
    condition_json: dict[str, Any] = Field(default_factory=dict)
    risk_tag: str
    severity: Literal["low", "medium", "high"] = "medium"
    enabled: bool = True


class ReplayTaskInput(BaseModel):
    file_path: str
    replay_speed: int = Field(default=10, ge=1)
    limit: int = Field(default=100, ge=1)
    model_version: str = "hgt_cuda_20260502_v2"


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

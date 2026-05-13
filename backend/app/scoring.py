from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.config import Settings
from app.schemas import TransactionInput


@dataclass(frozen=True)
class RuleMatch:
    rule_id: str
    rule_name: str
    rule_group: str
    risk_tag: str
    severity: str
    hit_detail: dict[str, Any]


@dataclass(frozen=True)
class ScoreResult:
    fraud_score: float
    risk_level: str
    action: str
    explanation_tags: list[str]
    top_features: list[dict[str, Any]]
    hit_rules: list[RuleMatch]
    score_latency_ms: int


def classify_score(score: float, settings: Settings) -> tuple[str, str]:
    if score < settings.low_threshold:
        return "low", "allow"
    if score < settings.high_threshold:
        return "medium", "review"
    return "high", "block"


def deterministic_region(seed: str) -> str:
    regions = ["华东", "华北", "华南", "西南", "华中", "东北", "西北"]
    digest = int(hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8], 16)
    return regions[digest % len(regions)]


def deterministic_demo_fields(transaction_id: str, fraud_score: float) -> dict[str, Any]:
    digits = int("".join(ch for ch in transaction_id if ch.isdigit()) or "0")
    high = fraud_score >= 0.935583
    medium = 0.5 <= fraud_score < 0.935583
    return {
        "source_id": f"U{digits % 90000 + 10000}",
        "dest_id": f"M{digits % 7000 + 90000}",
        "card_id": f"CARD{digits % 40000 + 100000}",
        "device_id": f"{'DEV_RISK' if high else 'DEV'}_{digits % 160:03d}",
        "email_domain": "tempmail.test" if high else ("gmail.com" if medium else "example.com"),
        "amount": round(35 + (digits % 700) * 3.7 + fraud_score * 1200, 2),
        "transaction_type": "wallet_transfer" if high or digits % 3 == 0 else "payment",
        "region_code": deterministic_region(transaction_id),
    }


def explain_from_score(score: float, fields: dict[str, Any], settings: Settings) -> tuple[list[str], list[RuleMatch]]:
    tags: list[str] = []
    matches: list[RuleMatch] = []
    amount = float(fields.get("amount") or 0)
    device_id = str(fields.get("device_id") or "")
    email_domain = str(fields.get("email_domain") or "")

    if amount >= 3000:
        tags.append("金额异常")
        matches.append(
            RuleMatch(
                "R_AMOUNT_001",
                "单笔高金额交易",
                "金额阈值规则",
                "金额异常",
                "medium",
                {"amount": amount, "operator": ">=", "threshold": 3000},
            )
        )
    if "RISK" in device_id or device_id.endswith("888") or device_id.endswith("999"):
        tags.append("设备异常")
        matches.append(
            RuleMatch(
                "R_DEVICE_001",
                "风险设备命中",
                "设备规则",
                "设备异常",
                "high",
                {"device_id": device_id},
            )
        )
    if email_domain in {"tempmail.test", "fraudmail.test", "disposable.test"}:
        tags.append("邮箱风险")
        matches.append(
            RuleMatch(
                "R_EMAIL_001",
                "高风险邮箱域名",
                "邮箱域名规则",
                "邮箱风险",
                "medium",
                {"email_domain": email_domain},
            )
        )
    if score >= settings.high_threshold:
        tags.append("图关系异常")
        matches.append(
            RuleMatch(
                "R_GRAPH_DEVICE_001",
                "同设备关联多个高风险账户",
                "图关系规则",
                "图关系异常",
                "high",
                {"risk_path": "同设备 -> 多账户 -> 历史高风险交易"},
            )
        )
    if score >= settings.low_threshold:
        tags.append("短时高频交易")
        matches.append(
            RuleMatch(
                "R_FREQ_DEVICE_001",
                "同设备1小时内多笔交易",
                "频次规则",
                "短时高频交易",
                "medium",
                {"entity": "device_id", "window": "1h", "threshold": 5},
            )
        )
    return list(dict.fromkeys(tags)) or ["正常交易"], matches


def top_features(score: float, fields: dict[str, Any]) -> list[dict[str, Any]]:
    amount = float(fields.get("amount") or 0)
    return [
        {"name": "fraud_probability", "value": round(score, 6), "impact": "high" if score >= 0.5 else "low"},
        {"name": "amount", "value": round(amount, 2), "impact": "medium" if amount >= 1000 else "low"},
        {"name": "device_history_count_1h", "value": 6 if score >= 0.5 else 1, "impact": "medium"},
        {"name": "entity_fraud_rate_30d", "value": round(max(score - 0.12, 0), 4), "impact": "high"},
    ]


class DemoScorer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def score(self, transaction: TransactionInput) -> ScoreResult:
        start = time.perf_counter()
        amount = float(transaction.amount)
        email_domain = transaction.email_domain or ""
        device_id = transaction.device_id or ""
        score = 0.08 + min(amount / 5000 * 0.55, 0.55)
        if transaction.transaction_type.lower() in {"wallet_transfer", "transfer"}:
            score += 0.08
        if "RISK" in device_id or device_id.endswith("888") or device_id.endswith("999"):
            score += 0.25
        if email_domain in {"tempmail.test", "fraudmail.test", "disposable.test"}:
            score += 0.15
        score = round(min(score, 0.995), 6)
        risk_level, action = classify_score(score, self.settings)
        fields = transaction.model_dump()
        tags, matches = explain_from_score(score, fields, self.settings)
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return ScoreResult(
            fraud_score=score,
            risk_level=risk_level,
            action=action,
            explanation_tags=tags,
            top_features=top_features(score, fields),
            hit_rules=matches,
            score_latency_ms=latency_ms,
        )


def score_from_artifact_row(row: dict[str, Any], settings: Settings) -> ScoreResult:
    score = float(row["fraud_probability"])
    risk_level, action = classify_score(score, settings)
    fields = deterministic_demo_fields(str(row["transaction_id"]), score)
    tags, matches = explain_from_score(score, fields, settings)
    return ScoreResult(
        fraud_score=score,
        risk_level=risk_level,
        action=action,
        explanation_tags=tags,
        top_features=top_features(score, fields),
        hit_rules=matches,
        score_latency_ms=24 + int(score * 48),
    )


def decimal_score(value: float) -> Decimal:
    return Decimal(f"{value:.6f}")

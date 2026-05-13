from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import (
    FraudModel,
    GraphRelation,
    ModelMetric,
    ReplayTask,
    ReviewTask,
    Rule,
    RuleHitRecord,
    Transaction,
    TransactionScore,
)
from app.scoring import (
    decimal_score,
    deterministic_demo_fields,
    explain_from_score,
    score_from_artifact_row,
)


def seed_demo_data(session: Session, settings: Settings) -> None:
    seed_models(session, settings)
    seed_rules(session)
    existing = session.scalar(select(func.count(Transaction.id)))
    if existing:
        return
    rows = load_score_rows(settings.artifact_dir, settings.seed_limit)
    for row in rows:
        insert_artifact_transaction(session, row, settings)
    session.commit()


def load_score_rows(artifact_dir: Path, limit: int) -> list[dict]:
    scores_path = artifact_dir / "scores.csv"
    if not scores_path.exists():
        return fallback_score_rows(limit)
    frame = pd.read_csv(scores_path, nrows=limit)
    return frame.to_dict(orient="records")


def fallback_score_rows(limit: int) -> list[dict]:
    rows = []
    for index in range(limit):
        score = [0.12, 0.42, 0.66, 0.88, 0.96][index % 5]
        rows.append(
            {
                "transaction_id": f"DEMO{index:06d}",
                "event_time": f"2026-05-12 09:{index % 60:02d}:00",
                "label": int(score > 0.9),
                "fraud_probability": score,
                "risk_level": "high" if score >= 0.935583 else ("medium" if score >= 0.5 else "low"),
                "decision": "block" if score >= 0.935583 else ("review" if score >= 0.5 else "allow"),
                "client_uid": f"client_{index % 40}",
            }
        )
    return rows


def seed_models(session: Session, settings: Settings) -> None:
    if session.scalar(select(func.count(FraudModel.id))):
        return
    metrics = read_metrics(settings.artifact_dir / "metrics.json")
    models = [
        FraudModel(
            model_id="M_BASELINE_20260428",
            model_name="旧图时序基线",
            model_type="Logistic Regression",
            model_version="graph_temporal_baseline_20260428",
            artifact_path="artifacts/ieee-cis-full-20260428-graph-temporal-baseline",
            threshold=Decimal("0.911147"),
            status="history",
            train_time="2026-04-28",
            description="表格化图时序特征基线，用于历史对照。",
        ),
        FraudModel(
            model_id="M_HGT_EARLY_20260430",
            model_name="HGT/CUDA 早期全量",
            model_type="HGT-GNN",
            model_version="hgt_cuda_20260430_v3",
            artifact_path="artifacts/ieee-cis-full-20260430-hgt-cuda-optimized-v3",
            threshold=Decimal("0.873114"),
            status="history",
            train_time="2026-04-30",
            description="首次完整 HGT/CUDA 全量结果，保留为 GNN 早期对照。",
        ),
        FraudModel(
            model_id="M_HGT_BEST_20260502",
            model_name="HGT/CUDA 当前最佳",
            model_type="HGT-GNN",
            model_version=settings.model_version,
            artifact_path=str(settings.artifact_dir),
            threshold=Decimal(str(settings.high_threshold)),
            status="online",
            train_time="2026-05-02",
            description="当前线上演示模型。历史和回放分数来自真实 HGT scores.csv；新增交易使用演示 scorer 兜底。",
        ),
    ]
    metrics_rows = [
        ModelMetric(
            model_version="graph_temporal_baseline_20260428",
            auc=Decimal("0.868819"),
            ap=Decimal("0.418465"),
            ks=Decimal("0.582881"),
            precision=Decimal("0.456125"),
            recall=Decimal("0.381152"),
            f1=Decimal("0.415282"),
            top10_recall=Decimal("0.615650"),
        ),
        ModelMetric(
            model_version="hgt_cuda_20260430_v3",
            auc=Decimal("0.836389"),
            ap=Decimal("0.142785"),
            ks=Decimal("0.556955"),
            precision=Decimal("0.281990"),
            recall=Decimal("0.236010"),
            f1=Decimal("0.256893"),
            top10_recall=Decimal("0.442175"),
        ),
        ModelMetric(
            model_version=settings.model_version,
            auc=Decimal(str(metrics.get("roc_auc", 0.968548))),
            ap=Decimal(str(metrics.get("average_precision", 0.746834))),
            ks=Decimal(str(metrics.get("ks", 0.825646))),
            precision=Decimal(str(metrics.get("precision", 0.769859))),
            recall=Decimal(str(metrics.get("recall", 0.67249))),
            f1=Decimal(str(metrics.get("f1", 0.717888))),
            top10_recall=Decimal(str(metrics.get("recall_at_review_rate", 0.894193))),
        ),
    ]
    session.add_all(models + metrics_rows)
    session.commit()


def read_metrics(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def seed_rules(session: Session) -> None:
    if session.scalar(select(func.count(Rule.id))):
        return
    session.add_all(
        [
            Rule(
                rule_id="R_AMOUNT_001",
                rule_name="单笔高金额交易",
                rule_group="金额阈值规则",
                rule_type="amount_threshold",
                priority=70,
                condition_json={"field": "amount", "operator": ">=", "threshold": 3000},
                risk_tag="金额异常",
                severity="medium",
            ),
            Rule(
                rule_id="R_DEVICE_001",
                rule_name="风险设备命中",
                rule_group="设备规则",
                rule_type="blacklist",
                priority=90,
                condition_json={"field": "device_id", "contains": "RISK"},
                risk_tag="设备异常",
                severity="high",
            ),
            Rule(
                rule_id="R_EMAIL_001",
                rule_name="高风险邮箱域名",
                rule_group="邮箱域名规则",
                rule_type="blacklist",
                priority=80,
                condition_json={"values": ["tempmail.test", "fraudmail.test", "disposable.test"]},
                risk_tag="邮箱风险",
                severity="medium",
            ),
            Rule(
                rule_id="R_FREQ_DEVICE_001",
                rule_name="同设备1小时内多笔交易",
                rule_group="频次规则",
                rule_type="frequency",
                priority=75,
                condition_json={
                    "entity": "device_id",
                    "window": "1h",
                    "metric": "transaction_count",
                    "operator": ">=",
                    "threshold": 5,
                },
                risk_tag="短时高频交易",
                severity="medium",
            ),
            Rule(
                rule_id="R_GRAPH_DEVICE_001",
                rule_name="同设备关联多个高风险账户",
                rule_group="图关系规则",
                rule_type="graph",
                priority=95,
                condition_json={"path": "device -> source -> high_risk_transaction"},
                risk_tag="图关系异常",
                severity="high",
            ),
        ]
    )
    session.commit()


def insert_artifact_transaction(session: Session, row: dict, settings: Settings) -> None:
    tx_id = str(row["transaction_id"])
    score_value = float(row["fraud_probability"])
    fields = deterministic_demo_fields(tx_id, score_value)
    score = score_from_artifact_row(row, settings)
    event_time = pd.to_datetime(row["event_time"]).to_pydatetime()
    transaction = Transaction(
        transaction_id=tx_id,
        event_time=event_time,
        source_id=fields["source_id"],
        dest_id=fields["dest_id"],
        card_id=fields["card_id"],
        device_id=fields["device_id"],
        email_domain=fields["email_domain"],
        amount=Decimal(str(fields["amount"])),
        transaction_type=fields["transaction_type"],
        region_code=fields["region_code"],
        raw_payload={**fields, "label": int(row.get("label", 0)), "artifact_source": "scores.csv"},
    )
    score_record = TransactionScore(
        score_id=f"SC{tx_id}",
        transaction_id=tx_id,
        fraud_score=decimal_score(score.fraud_score),
        risk_level=score.risk_level,
        action=score.action,
        model_version=settings.model_version,
        low_threshold=Decimal(str(settings.low_threshold)),
        high_threshold=Decimal(str(settings.high_threshold)),
        explanation_tags=score.explanation_tags,
        top_features=score.top_features,
        score_latency_ms=score.score_latency_ms,
        scored_at=datetime.now(),
    )
    session.add(transaction)
    session.add(score_record)
    for match in score.hit_rules:
        session.add(
            RuleHitRecord(
                hit_id=f"HIT{uuid4().hex[:18]}",
                transaction_id=tx_id,
                rule_id=match.rule_id,
                rule_name=match.rule_name,
                risk_tag=match.risk_tag,
                severity=match.severity,
                hit_detail=match.hit_detail,
            )
        )
    if score.action == "review":
        session.add(
            ReviewTask(
                review_id=f"RV{tx_id}",
                transaction_id=tx_id,
                review_status="待审核",
            )
        )
    insert_graph_relations(session, tx_id, event_time, fields, score.risk_level)


def insert_graph_relations(session: Session, tx_id: str, event_time: datetime, fields: dict, risk_level: str) -> None:
    relations = [
        ("transaction", tx_id, "source", fields["source_id"], "initiated_by"),
        ("transaction", tx_id, "destination", fields["dest_id"], "sent_to"),
        ("transaction", tx_id, "card", fields["card_id"], "used_card"),
        ("transaction", tx_id, "device", fields["device_id"], "used_device"),
        ("transaction", tx_id, "email_domain", fields["email_domain"], "used_email_domain"),
        ("transaction", tx_id, "address", fields["region_code"], "mapped_region"),
        ("device", fields["device_id"], "source", fields["source_id"], "associated_account"),
        ("source", fields["source_id"], "transaction", tx_id, "historical_event"),
    ]
    for src_type, src_id, dst_type, dst_id, relation in relations:
        session.add(
            GraphRelation(
                transaction_id=tx_id,
                src_type=src_type,
                src_id=str(src_id),
                dst_type=dst_type,
                dst_id=str(dst_id),
                relation=relation,
                risk_level=risk_level,
                event_time=event_time,
            )
        )


def create_replay_task(session: Session, file_path: str, replay_speed: int, limit: int, model_version: str) -> ReplayTask:
    task = ReplayTask(
        task_id=f"RP{uuid4().hex[:18]}",
        file_path=file_path,
        replay_speed=replay_speed,
        limit=limit,
        model_version=model_version,
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    return task

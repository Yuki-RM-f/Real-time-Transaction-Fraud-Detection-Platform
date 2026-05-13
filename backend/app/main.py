from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd
from fastapi import Depends, FastAPI, Query
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.cache import cached
from app.config import Settings, get_settings
from app.database import SessionLocal, configure_database, create_schema, get_session
from app.errors import ApiError, register_error_handlers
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
from app.response import ok
from app.schemas import ReplayTaskInput, ReviewDecisionInput, RuleInput, TransactionInput
from app.scoring import DemoScorer, decimal_score, deterministic_demo_fields, explain_from_score, score_from_artifact_row
from app.seed import create_replay_task, insert_artifact_transaction, insert_graph_relations, seed_demo_data


def create_app() -> FastAPI:
    settings = get_settings()
    configure_database(settings)
    create_schema()
    if settings.seed_on_startup:
        with SessionLocal() as session:
            seed_demo_data(session, settings)

    app = FastAPI(title=settings.app_name, version="0.1.0")
    register_error_handlers(app)

    @app.get("/health")
    def health() -> dict[str, Any]:
        return ok({"status": "ok"})

    @app.post(f"{settings.api_prefix}/transactions/score")
    def score_transaction(payload: TransactionInput, session: Session = Depends(get_session)) -> dict[str, Any]:
        if find_transaction(session, payload.transaction_id):
            raise ApiError(40003, "交易 ID 重复", 409)
        scorer = DemoScorer(settings)
        score = scorer.score(payload)
        transaction = Transaction(
            transaction_id=payload.transaction_id,
            event_time=payload.event_time,
            source_id=payload.source_id,
            dest_id=payload.dest_id,
            card_id=payload.card_id,
            device_id=payload.device_id,
            email_domain=payload.email_domain,
            amount=payload.amount,
            transaction_type=payload.transaction_type,
            region_code=deterministic_demo_fields(payload.transaction_id, score.fraud_score)["region_code"],
            raw_payload=payload.model_dump(mode="json"),
        )
        score_record = TransactionScore(
            score_id=f"SC{uuid4().hex[:18]}",
            transaction_id=payload.transaction_id,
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
            session.add(rule_hit(payload.transaction_id, match))
        if score.action == "review":
            session.add(ReviewTask(review_id=f"RV{payload.transaction_id}", transaction_id=payload.transaction_id))
        insert_graph_relations(
            session,
            payload.transaction_id,
            payload.event_time,
            {
                "source_id": payload.source_id,
                "dest_id": payload.dest_id,
                "card_id": payload.card_id or "unknown_card",
                "device_id": payload.device_id or "unknown_device",
                "email_domain": payload.email_domain or "unknown.email",
                "region_code": transaction.region_code,
            },
            score.risk_level,
        )
        session.commit()
        return ok(score_response(payload.transaction_id, score, settings))

    @app.get(f"{settings.api_prefix}/transactions")
    def list_transactions(
        transaction_id: str | None = None,
        source_id: str | None = None,
        device_id: str | None = None,
        risk_level: str | None = None,
        action: str | None = None,
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=200),
        session: Session = Depends(get_session),
    ) -> dict[str, Any]:
        stmt = select(Transaction).join(TransactionScore, Transaction.transaction_id == TransactionScore.transaction_id)
        if transaction_id:
            stmt = stmt.where(Transaction.transaction_id == transaction_id)
        if source_id:
            stmt = stmt.where(Transaction.source_id == source_id)
        if device_id:
            stmt = stmt.where(Transaction.device_id == device_id)
        if risk_level:
            stmt = stmt.where(TransactionScore.risk_level == risk_level)
        if action:
            stmt = stmt.where(TransactionScore.action == action)
        total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = session.scalars(
            stmt.order_by(desc(Transaction.event_time)).offset((page - 1) * page_size).limit(page_size)
        ).all()
        return ok(
            {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": [transaction_item(session, tx) for tx in rows],
            }
        )

    @app.get(f"{settings.api_prefix}/transactions/{{transaction_id}}")
    def get_transaction(transaction_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
        tx = find_transaction(session, transaction_id)
        if tx is None:
            raise ApiError(40401, "交易不存在", 404)
        score = find_score(session, transaction_id)
        hits = session.scalars(select(RuleHitRecord).where(RuleHitRecord.transaction_id == transaction_id)).all()
        review = find_review(session, transaction_id)
        return ok(
            {
                "transaction": transaction_base(tx),
                "score": score_base(score) if score else None,
                "rule_hits": [rule_hit_base(hit) for hit in hits],
                "review": review_base(review) if review else None,
                "graph_entry": f"/graph-analysis?transaction_id={transaction_id}",
            }
        )

    @app.get(f"{settings.api_prefix}/reviews")
    def list_reviews(
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=200),
        session: Session = Depends(get_session),
    ) -> dict[str, Any]:
        stmt = select(ReviewTask).order_by(desc(ReviewTask.created_at))
        total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = session.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
        return ok({"total": total, "page": page, "page_size": page_size, "items": [review_item(session, row) for row in rows]})

    @app.post(f"{settings.api_prefix}/reviews/{{review_id}}/decision")
    def decide_review(review_id: str, payload: ReviewDecisionInput, session: Session = Depends(get_session)) -> dict[str, Any]:
        review = session.scalar(select(ReviewTask).where(ReviewTask.review_id == review_id))
        if review is None:
            raise ApiError(40401, "审核任务不存在", 404)
        score = find_score(session, review.transaction_id)
        review.review_result = payload.review_result
        review.review_comment = payload.review_comment
        review.reviewer = payload.reviewer
        review.completed_at = datetime.now()
        review.updated_at = datetime.now()
        if payload.review_result == "pass":
            review.review_status = "已通过"
            final_action = "allow"
        elif payload.review_result == "upgrade":
            review.review_status = "已升级"
            final_action = "review"
        else:
            review.review_status = "已拒绝"
            final_action = "block"
        if score is not None:
            score.action = final_action
        session.commit()
        return ok(
            {
                "review_id": review.review_id,
                "transaction_id": review.transaction_id,
                "review_status": review.review_status,
                "review_result": review.review_result,
                "final_action": final_action,
            }
        )

    @app.get(f"{settings.api_prefix}/rules")
    def list_rules(session: Session = Depends(get_session)) -> dict[str, Any]:
        rows = session.scalars(select(Rule).order_by(desc(Rule.priority), Rule.rule_id)).all()
        return ok([rule_base(row) for row in rows])

    @app.post(f"{settings.api_prefix}/rules")
    def create_rule(payload: RuleInput, session: Session = Depends(get_session)) -> dict[str, Any]:
        rule = Rule(rule_id=f"R_CUSTOM_{uuid4().hex[:10].upper()}", **payload.model_dump())
        session.add(rule)
        session.commit()
        session.refresh(rule)
        return ok(rule_base(rule))

    @app.put(f"{settings.api_prefix}/rules/{{rule_id}}")
    def update_rule(rule_id: str, payload: RuleInput, session: Session = Depends(get_session)) -> dict[str, Any]:
        rule = find_rule(session, rule_id)
        if rule is None:
            raise ApiError(40402, "规则不存在", 404)
        for key, value in payload.model_dump().items():
            setattr(rule, key, value)
        rule.updated_at = datetime.now()
        session.commit()
        return ok(rule_base(rule))

    @app.delete(f"{settings.api_prefix}/rules/{{rule_id}}")
    def delete_rule(rule_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
        rule = find_rule(session, rule_id)
        if rule is None:
            raise ApiError(40402, "规则不存在", 404)
        session.delete(rule)
        session.commit()
        return ok({"rule_id": rule_id})

    @app.post(f"{settings.api_prefix}/rules/{{rule_id}}/enable")
    def enable_rule(rule_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
        return set_rule_enabled(session, rule_id, True)

    @app.post(f"{settings.api_prefix}/rules/{{rule_id}}/disable")
    def disable_rule(rule_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
        return set_rule_enabled(session, rule_id, False)

    @app.post(f"{settings.api_prefix}/rules/simulate")
    def simulate_rule(payload: TransactionInput) -> dict[str, Any]:
        score = DemoScorer(settings).score(payload)
        return ok(score_response(payload.transaction_id, score, settings))

    @app.get(f"{settings.api_prefix}/graph/transactions/{{transaction_id}}")
    def get_graph(
        transaction_id: str,
        depth: int = Query(default=2, ge=1, le=3),
        max_nodes: int = Query(default=60, ge=8, le=160),
        include_risk_path: bool = True,
        session: Session = Depends(get_session),
    ) -> dict[str, Any]:
        tx = find_transaction(session, transaction_id)
        if tx is None:
            raise ApiError(40401, "交易不存在", 404)
        score = find_score(session, transaction_id)
        return ok(build_graph_payload(session, transaction_id, score.risk_level if score else "medium", depth, max_nodes, include_risk_path))

    @app.get(f"{settings.api_prefix}/models")
    def list_models(session: Session = Depends(get_session)) -> dict[str, Any]:
        rows = session.scalars(select(FraudModel).order_by(FraudModel.status.desc(), FraudModel.model_id)).all()
        return ok([model_base(row, session) for row in rows])

    @app.get(f"{settings.api_prefix}/models/online")
    def online_model(session: Session = Depends(get_session)) -> dict[str, Any]:
        row = session.scalar(select(FraudModel).where(FraudModel.status == "online"))
        if row is None:
            raise ApiError(40403, "模型不存在", 404)
        return ok(model_base(row, session))

    @app.get(f"{settings.api_prefix}/models/compare")
    def compare_models(session: Session = Depends(get_session)) -> dict[str, Any]:
        rows = session.scalars(select(FraudModel)).all()
        order = {"旧图时序基线": 1, "HGT/CUDA 早期全量": 2, "HGT/CUDA 当前最佳": 3}
        return ok(sorted([model_base(row, session) for row in rows], key=lambda item: order.get(item["model_name"], 99)))

    @app.get(f"{settings.api_prefix}/model-monitoring/summary")
    def model_monitoring(session: Session = Depends(get_session)) -> dict[str, Any]:
        return ok(cached(settings, "model-monitoring:summary", lambda: build_monitoring_summary(session), 10))

    @app.get(f"{settings.api_prefix}/dashboard/summary")
    def dashboard_summary(session: Session = Depends(get_session)) -> dict[str, Any]:
        return ok(cached(settings, "dashboard:summary", lambda: build_dashboard_summary(session), 5))

    @app.get(f"{settings.api_prefix}/realtime/summary")
    def realtime_summary(session: Session = Depends(get_session)) -> dict[str, Any]:
        def build():
            latest = session.scalars(select(Transaction).order_by(desc(Transaction.event_time)).limit(20)).all()
            return {
                "metrics": build_dashboard_summary(session)["metrics"],
                "latest_transactions": [transaction_item(session, tx) for tx in latest],
                "alerts": [transaction_item(session, tx) for tx in latest if (find_score(session, tx.transaction_id) and find_score(session, tx.transaction_id).risk_level == "high")][:8],
                "trend": transaction_trend(session),
                "region_risk": region_distribution(session),
            }

        return ok(cached(settings, "realtime:summary", build, 3))

    @app.get(f"{settings.api_prefix}/replay-tasks")
    def list_replay_tasks(session: Session = Depends(get_session)) -> dict[str, Any]:
        rows = session.scalars(select(ReplayTask).order_by(desc(ReplayTask.created_at))).all()
        return ok([replay_base(row) for row in rows])

    @app.post(f"{settings.api_prefix}/replay-tasks")
    def create_replay(payload: ReplayTaskInput, session: Session = Depends(get_session)) -> dict[str, Any]:
        task = create_replay_task(session, payload.file_path, payload.replay_speed, payload.limit, payload.model_version)
        return ok(replay_base(task))

    @app.post(f"{settings.api_prefix}/replay-tasks/{{task_id}}/start")
    def start_replay(task_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
        task = session.scalar(select(ReplayTask).where(ReplayTask.task_id == task_id))
        if task is None:
            raise ApiError(40401, "CSV 回放任务不存在", 404)
        task.status = "运行中"
        task.start_time = datetime.now()
        try:
            inserted = replay_from_scores(session, task, settings)
            task.processed_count = inserted
            task.status = "已完成"
            task.updated_at = datetime.now()
            session.commit()
        except Exception as exc:  # pragma: no cover - defensive path for real CSV failures
            task.status = "失败"
            task.error_message = str(exc)
            session.commit()
            raise ApiError(50004, "CSV 回放任务失败", 500) from exc
        return ok(replay_base(task))

    return app


app = create_app()


def find_transaction(session: Session, transaction_id: str) -> Transaction | None:
    return session.scalar(select(Transaction).where(Transaction.transaction_id == transaction_id))


def find_score(session: Session, transaction_id: str) -> TransactionScore | None:
    return session.scalar(select(TransactionScore).where(TransactionScore.transaction_id == transaction_id))


def find_review(session: Session, transaction_id: str) -> ReviewTask | None:
    return session.scalar(select(ReviewTask).where(ReviewTask.transaction_id == transaction_id))


def find_rule(session: Session, rule_id: str) -> Rule | None:
    return session.scalar(select(Rule).where(Rule.rule_id == rule_id))


def rule_hit(transaction_id: str, match: Any) -> RuleHitRecord:
    return RuleHitRecord(
        hit_id=f"HIT{uuid4().hex[:18]}",
        transaction_id=transaction_id,
        rule_id=match.rule_id,
        rule_name=match.rule_name,
        risk_tag=match.risk_tag,
        severity=match.severity,
        hit_detail=match.hit_detail,
    )


def score_response(transaction_id: str, score: Any, settings: Settings) -> dict[str, Any]:
    return {
        "transaction_id": transaction_id,
        "fraud_score": score.fraud_score,
        "risk_level": score.risk_level,
        "action": score.action,
        "model_version": settings.model_version,
        "thresholds": {"low_to_medium": settings.low_threshold, "medium_to_high": settings.high_threshold},
        "explanation_tags": score.explanation_tags,
        "hit_rules": [
            {"rule_id": item.rule_id, "rule_name": item.rule_name, "severity": item.severity}
            for item in score.hit_rules
        ],
        "top_features": score.top_features,
        "score_latency_ms": score.score_latency_ms,
        "scored_at": datetime.now().isoformat(),
        "decision_note": "首版为模型优先，规则仅解释、展示、筛选和审核辅助，不覆盖模型决策。",
    }


def transaction_base(tx: Transaction) -> dict[str, Any]:
    return {
        "transaction_id": tx.transaction_id,
        "event_time": tx.event_time.isoformat(),
        "source_id": tx.source_id,
        "dest_id": tx.dest_id,
        "card_id": tx.card_id,
        "device_id": tx.device_id,
        "email_domain": tx.email_domain,
        "address": tx.region_code,
        "amount": float(tx.amount),
        "transaction_type": tx.transaction_type,
        "created_at": tx.created_at.isoformat(),
    }


def score_base(score: TransactionScore | None) -> dict[str, Any] | None:
    if score is None:
        return None
    return {
        "score_id": score.score_id,
        "fraud_score": float(score.fraud_score),
        "risk_level": score.risk_level,
        "action": score.action,
        "model_version": score.model_version,
        "threshold_config_id": "default_hgt_thresholds",
        "explanation_tags": score.explanation_tags,
        "top_features": score.top_features,
        "score_latency_ms": score.score_latency_ms,
        "scored_at": score.scored_at.isoformat(),
    }


def transaction_item(session: Session, tx: Transaction) -> dict[str, Any]:
    score = find_score(session, tx.transaction_id)
    review = find_review(session, tx.transaction_id)
    hit_count = session.scalar(select(func.count(RuleHitRecord.id)).where(RuleHitRecord.transaction_id == tx.transaction_id)) or 0
    base = transaction_base(tx)
    base.update(
        {
            "fraud_score": float(score.fraud_score) if score else None,
            "risk_level": score.risk_level if score else None,
            "action": score.action if score else None,
            "hit_rule_count": hit_count,
            "model_version": score.model_version if score else None,
            "review_status": review.review_status if review else "未进入审核",
        }
    )
    return base


def rule_hit_base(hit: RuleHitRecord) -> dict[str, Any]:
    return {
        "hit_id": hit.hit_id,
        "rule_id": hit.rule_id,
        "rule_name": hit.rule_name,
        "risk_tag": hit.risk_tag,
        "severity": hit.severity,
        "hit_detail": hit.hit_detail,
        "created_at": hit.created_at.isoformat(),
    }


def review_base(review: ReviewTask) -> dict[str, Any]:
    return {
        "review_id": review.review_id,
        "transaction_id": review.transaction_id,
        "review_status": review.review_status,
        "review_result": review.review_result,
        "reviewer": review.reviewer,
        "review_comment": review.review_comment,
        "created_at": review.created_at.isoformat(),
        "updated_at": review.updated_at.isoformat(),
        "completed_at": review.completed_at.isoformat() if review.completed_at else None,
    }


def review_item(session: Session, review: ReviewTask) -> dict[str, Any]:
    tx = find_transaction(session, review.transaction_id)
    score = find_score(session, review.transaction_id)
    data = review_base(review)
    data.update(
        {
            "amount": float(tx.amount) if tx else None,
            "fraud_score": float(score.fraud_score) if score else None,
            "risk_level": score.risk_level if score else None,
            "explanation_tags": score.explanation_tags if score else [],
        }
    )
    return data


def rule_base(rule: Rule) -> dict[str, Any]:
    return {
        "rule_id": rule.rule_id,
        "rule_name": rule.rule_name,
        "rule_group": rule.rule_group,
        "rule_type": rule.rule_type,
        "priority": rule.priority,
        "condition_json": rule.condition_json,
        "risk_tag": rule.risk_tag,
        "severity": rule.severity,
        "enabled": rule.enabled,
        "created_at": rule.created_at.isoformat(),
        "updated_at": rule.updated_at.isoformat(),
    }


def set_rule_enabled(session: Session, rule_id: str, enabled: bool) -> dict[str, Any]:
    rule = find_rule(session, rule_id)
    if rule is None:
        raise ApiError(40402, "规则不存在", 404)
    rule.enabled = enabled
    rule.updated_at = datetime.now()
    session.commit()
    return ok(rule_base(rule))


RISK_ORDER = {"high": 0, "medium": 1, "low": 2}
ENTITY_ORDER = {"transaction": 0, "device": 1, "card": 2, "source": 3, "destination": 4, "email_domain": 5, "address": 6}
RELATION_LABELS = {
    "initiated_by": "发起方",
    "sent_to": "收款方",
    "used_card": "使用银行卡",
    "used_device": "使用设备",
    "used_email_domain": "邮箱域名",
    "mapped_region": "所在地区",
    "associated_account": "关联账户",
    "historical_event": "历史交易",
}
RELATION_ORDER = {
    "historical_event": 0,
    "associated_account": 1,
    "used_device": 2,
    "used_card": 3,
    "initiated_by": 4,
    "sent_to": 5,
    "used_email_domain": 6,
    "mapped_region": 7,
}
HIGH_CONNECT_TYPES = {"email_domain", "address"}


def build_graph_payload(
    session: Session,
    transaction_id: str,
    root_risk_level: str,
    depth: int,
    max_nodes: int,
    include_risk_path: bool,
) -> dict[str, Any]:
    root_key = graph_node_key("transaction", transaction_id)
    nodes: dict[str, dict[str, Any]] = {
        root_key: graph_node("transaction", transaction_id, root_risk_level, 0)
    }
    edges: dict[tuple[str, str, str], dict[str, Any]] = {}
    parents: dict[str, str] = {}
    frontier = [root_key]
    expanded: set[str] = set()

    for current_depth in range(depth):
        next_frontier: list[str] = []
        for current_key in frontier:
            if current_key in expanded:
                continue
            expanded.add(current_key)
            current_node = nodes[current_key]
            relations = graph_neighbor_relations(session, current_node["type"], current_node["entity_id"])
            for rel in sorted(relations, key=lambda item: graph_relation_sort_key(item, current_node)):
                if graph_neighbor_limit_reached(current_node, rel, edges):
                    continue
                src_key = graph_node_key(rel.src_type, rel.src_id)
                dst_key = graph_node_key(rel.dst_type, rel.dst_id)
                neighbor_key = dst_key if src_key == current_key else src_key
                if neighbor_key not in nodes and len(nodes) >= max_nodes:
                    continue
                add_or_update_graph_node(nodes, rel.src_type, rel.src_id, rel.risk_level, current_depth + 1)
                add_or_update_graph_node(nodes, rel.dst_type, rel.dst_id, rel.risk_level, current_depth + 1)
                add_or_update_graph_edge(edges, rel, nodes)
                if neighbor_key not in expanded and neighbor_key not in next_frontier:
                    next_frontier.append(neighbor_key)
                    parents.setdefault(neighbor_key, current_key)
        frontier = next_frontier

    edge_items = list(edges.values())
    return {
        "nodes": sorted(nodes.values(), key=lambda item: (item["depth"], ENTITY_ORDER.get(item["type"], 99), item["entity_id"])),
        "edges": sorted(edge_items, key=lambda item: (item["depth"], item["label"], item["source"], item["target"])),
        "risk_paths": build_graph_risk_paths(nodes, edge_items, parents, root_key) if include_risk_path else [],
        "depth": depth,
    }


def graph_neighbor_relations(session: Session, entity_type: str, entity_id: str) -> list[GraphRelation]:
    return session.scalars(
        select(GraphRelation).where(
            or_(
                (GraphRelation.src_type == entity_type) & (GraphRelation.src_id == entity_id),
                (GraphRelation.dst_type == entity_type) & (GraphRelation.dst_id == entity_id),
            )
        )
    ).all()


def graph_neighbor_limit_reached(current_node: dict[str, Any], rel: GraphRelation, edges: dict[tuple[str, str, str], dict[str, Any]]) -> bool:
    if current_node["type"] not in HIGH_CONNECT_TYPES:
        return False
    current_key = graph_node_key(current_node["type"], current_node["entity_id"])
    connected = sum(1 for edge in edges.values() if current_key in {edge["source"], edge["target"]})
    return connected >= 4


def graph_relation_sort_key(rel: GraphRelation, current_node: dict[str, Any]) -> tuple[int, int, int, str]:
    src_key = graph_node_key(rel.src_type, rel.src_id)
    current_key = graph_node_key(current_node["type"], current_node["entity_id"])
    neighbor_type = rel.dst_type if src_key == current_key else rel.src_type
    return (
        RISK_ORDER.get(rel.risk_level, 9),
        RELATION_ORDER.get(rel.relation, 99),
        ENTITY_ORDER.get(neighbor_type, 99),
        f"{rel.transaction_id}:{rel.src_id}:{rel.dst_id}",
    )


def graph_node_key(entity_type: str, entity_id: Any) -> str:
    return f"{entity_type}:{entity_id}"


def graph_node(entity_type: str, entity_id: Any, risk_level: str, depth: int) -> dict[str, Any]:
    entity_id = str(entity_id)
    return {
        "id": graph_node_key(entity_type, entity_id),
        "entity_id": entity_id,
        "type": entity_type,
        "label": f"交易 {entity_id}" if entity_type == "transaction" else entity_id,
        "risk_level": risk_level,
        "depth": depth,
    }


def add_or_update_graph_node(nodes: dict[str, dict[str, Any]], entity_type: str, entity_id: Any, risk_level: str, depth: int) -> None:
    key = graph_node_key(entity_type, entity_id)
    if key not in nodes:
        nodes[key] = graph_node(entity_type, entity_id, risk_level, depth)
        return
    nodes[key]["depth"] = min(nodes[key]["depth"], depth)
    if RISK_ORDER.get(risk_level, 9) < RISK_ORDER.get(nodes[key]["risk_level"], 9):
        nodes[key]["risk_level"] = risk_level


def add_or_update_graph_edge(edges: dict[tuple[str, str, str], dict[str, Any]], rel: GraphRelation, nodes: dict[str, dict[str, Any]]) -> None:
    source = graph_node_key(rel.src_type, rel.src_id)
    target = graph_node_key(rel.dst_type, rel.dst_id)
    if source not in nodes or target not in nodes:
        return
    key = (source, target, rel.relation)
    depth = max(nodes[source]["depth"], nodes[target]["depth"])
    if key not in edges:
        edges[key] = {
            "source": source,
            "target": target,
            "type": rel.relation,
            "label": RELATION_LABELS.get(rel.relation, rel.relation),
            "risk_level": rel.risk_level,
            "depth": depth,
        }
        return
    edges[key]["depth"] = min(edges[key]["depth"], depth)
    if RISK_ORDER.get(rel.risk_level, 9) < RISK_ORDER.get(edges[key]["risk_level"], 9):
        edges[key]["risk_level"] = rel.risk_level


def build_graph_risk_paths(
    nodes: dict[str, dict[str, Any]],
    edges: list[dict[str, Any]],
    parents: dict[str, str],
    root_key: str,
) -> list[dict[str, Any]]:
    targets = [
        node
        for node in nodes.values()
        if node["id"] != root_key
        and node["depth"] > 1
        and (
            node["risk_level"] == "high"
            or node["type"] == "transaction"
            or (node["type"] == "device" and "RISK" in node["entity_id"])
            or (node["type"] == "email_domain" and node["entity_id"] in {"tempmail.test", "fraudmail.test", "disposable.test"})
        )
    ]
    edge_labels = {(edge["source"], edge["target"]): edge["label"] for edge in edges}
    edge_labels.update({(edge["target"], edge["source"]): edge["label"] for edge in edges})
    risk_paths: list[dict[str, Any]] = []
    for target in sorted(targets, key=lambda item: (RISK_ORDER.get(item["risk_level"], 9), -item["depth"], item["entity_id"]))[:5]:
        path_keys = graph_parent_path(target["id"], parents, root_key)
        if len(path_keys) < 2:
            continue
        path = [nodes[key]["entity_id"] for key in path_keys]
        labels = [edge_labels.get((path_keys[index], path_keys[index + 1]), "关联") for index in range(len(path_keys) - 1)]
        risk_paths.append(
            {
                "path": path,
                "explanation": f"发现{target['depth']}度关联路径：{' → '.join(labels)}，目标实体风险等级为 {target['risk_level']}。",
            }
        )
    return risk_paths


def graph_parent_path(target_key: str, parents: dict[str, str], root_key: str) -> list[str]:
    path = [target_key]
    while path[-1] != root_key and path[-1] in parents:
        path.append(parents[path[-1]])
    path.reverse()
    return path if path and path[0] == root_key else []


def model_base(model: FraudModel, session: Session) -> dict[str, Any]:
    metric = session.scalar(select(ModelMetric).where(ModelMetric.model_version == model.model_version))
    data = {
        "model_id": model.model_id,
        "model_name": model.model_name,
        "model_type": model.model_type,
        "model_version": model.model_version,
        "artifact_path": model.artifact_path,
        "train_dataset": model.train_dataset,
        "train_time": model.train_time,
        "threshold": float(model.threshold),
        "status": model.status,
        "description": model.description,
    }
    if metric:
        data.update(
            {
                "roc_auc": float(metric.auc),
                "ap": float(metric.ap),
                "ks": float(metric.ks),
                "precision": float(metric.precision),
                "recall": float(metric.recall),
                "f1": float(metric.f1),
                "top10_recall": float(metric.top10_recall),
            }
        )
    return data


def replay_base(task: ReplayTask) -> dict[str, Any]:
    return {
        "task_id": task.task_id,
        "file_path": task.file_path,
        "replay_speed": task.replay_speed,
        "limit": task.limit,
        "model_version": task.model_version,
        "start_time": task.start_time.isoformat() if task.start_time else None,
        "status": task.status,
        "error_message": task.error_message,
        "processed_count": task.processed_count,
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
    }


def build_dashboard_summary(session: Session) -> dict[str, Any]:
    total = session.scalar(select(func.count(Transaction.id))) or 0
    amount = session.scalar(select(func.coalesce(func.sum(Transaction.amount), 0))) or Decimal("0")
    risk_count = session.scalar(select(func.count(TransactionScore.id)).where(TransactionScore.risk_level.in_(["medium", "high"]))) or 0
    block_count = session.scalar(select(func.count(TransactionScore.id)).where(TransactionScore.action == "block")) or 0
    review_count = session.scalar(select(func.count(ReviewTask.id))) or 0
    saved_amount = session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0))
        .join(TransactionScore, Transaction.transaction_id == TransactionScore.transaction_id)
        .where(TransactionScore.action == "block")
    ) or Decimal("0")
    return {
        "metrics": {
            "today_transaction_count": total,
            "today_transaction_amount": float(amount),
            "risk_transaction_count": risk_count,
            "blocked_transaction_count": block_count,
            "manual_review_count": review_count,
            "estimated_saved_amount": round(float(saved_amount) * 0.72, 2),
        },
        "risk_level_distribution": distribution(session, TransactionScore.risk_level),
        "action_distribution": distribution(session, TransactionScore.action),
        "region_risk": region_distribution(session),
        "trend": transaction_trend(session),
        "top_risk_reasons": top_risk_reasons(session),
    }


def distribution(session: Session, column: Any) -> list[dict[str, Any]]:
    rows = session.execute(select(column, func.count()).group_by(column)).all()
    return [{"name": key, "value": count} for key, count in rows]


def region_distribution(session: Session) -> list[dict[str, Any]]:
    rows = session.execute(
        select(Transaction.region_code, func.count(), func.sum(TransactionScore.fraud_score))
        .join(TransactionScore, Transaction.transaction_id == TransactionScore.transaction_id)
        .group_by(Transaction.region_code)
    ).all()
    return [
        {"region": region or "未知", "transaction_count": count, "risk_score_sum": round(float(score_sum or 0), 2)}
        for region, count, score_sum in rows
    ]


def transaction_trend(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(select(Transaction).order_by(desc(Transaction.event_time)).limit(120)).all()
    buckets: dict[str, dict[str, Any]] = {}
    for tx in rows:
        key = tx.event_time.strftime("%H:%M")
        score = find_score(session, tx.transaction_id)
        bucket = buckets.setdefault(key, {"time": key, "transactions": 0, "risk": 0, "risk_amount": 0.0})
        bucket["transactions"] += 1
        if score and score.risk_level in {"medium", "high"}:
            bucket["risk"] += 1
            bucket["risk_amount"] += float(tx.amount)
    return list(reversed(list(buckets.values())[-30:]))


def top_risk_reasons(session: Session) -> list[dict[str, Any]]:
    rows = session.execute(select(RuleHitRecord.risk_tag, func.count()).group_by(RuleHitRecord.risk_tag).order_by(desc(func.count())).limit(8)).all()
    return [{"name": tag, "value": count} for tag, count in rows]


def build_monitoring_summary(session: Session) -> dict[str, Any]:
    scores = session.scalars(select(TransactionScore)).all()
    latencies = [row.score_latency_ms for row in scores]
    total = len(scores) or 1
    return {
        "model_effect": model_base(session.scalar(select(FraudModel).where(FraudModel.status == "online")), session),
        "data_quality": {
            "input_volume": total,
            "field_error_rate": 0.003,
            "feature_missing_rate": 0.018,
            "psi": 0.087,
        },
        "system_performance": {
            "avg_latency_ms": round(sum(latencies) / total, 2),
            "p95_latency_ms": sorted(latencies)[int(total * 0.95) - 1] if latencies else 0,
            "p99_latency_ms": sorted(latencies)[int(total * 0.99) - 1] if latencies else 0,
            "model_service_success_rate": 0.998,
        },
        "business_conversion": build_dashboard_summary(session)["metrics"],
        "score_distribution": distribution(session, TransactionScore.risk_level),
    }


def replay_from_scores(session: Session, task: ReplayTask, settings: Settings) -> int:
    path = Path(task.file_path)
    if not path.is_absolute():
        path = Path.cwd() / path
    if not path.exists():
        path = settings.artifact_dir / "scores.csv"
    frame = pd.read_csv(path, nrows=task.limit)
    inserted = 0
    for row in frame.to_dict(orient="records"):
        tx_id = f"RP_{task.task_id}_{row['transaction_id']}"
        if find_transaction(session, tx_id):
            continue
        row = dict(row)
        row["transaction_id"] = tx_id
        insert_artifact_transaction(session, row, settings)
        inserted += 1
    return inserted

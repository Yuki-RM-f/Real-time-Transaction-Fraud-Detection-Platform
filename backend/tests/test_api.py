from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def make_client(tmp_path, monkeypatch) -> TestClient:
    db_path = tmp_path / "fraud_platform_test.sqlite3"
    artifact_dir = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "model_artifacts"
        / "hgt_cuda_20260502_v2"
    )
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("ARTIFACT_DIR", str(artifact_dir))
    monkeypatch.setenv("SEED_ON_STARTUP", "true")
    monkeypatch.setenv("SEED_LIMIT", "240")

    from app.main import create_app

    return TestClient(create_app())


def test_score_transaction_returns_high_risk_and_rejects_duplicate(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    payload = {
        "transaction_id": "T_TEST_HIGH_001",
        "event_time": "2026-05-12T15:30:00+08:00",
        "source_id": "U10001",
        "dest_id": "M90001",
        "card_id": "CARD123456",
        "device_id": "DEV_RISK_888",
        "email_domain": "tempmail.test",
        "amount": 4200.50,
        "transaction_type": "wallet_transfer",
    }

    response = client.post("/api/v1/transactions/score", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["risk_level"] == "high"
    assert body["data"]["action"] == "block"
    assert body["data"]["thresholds"]["medium_to_high"] == 0.935583
    assert "规则仅解释" in body["data"]["decision_note"]

    duplicate = client.post("/api/v1/transactions/score", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == 40003


def test_missing_required_transaction_field_uses_prd_error_code(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    response = client.post(
        "/api/v1/transactions/score",
        json={
            "transaction_id": "T_BAD_001",
            "event_time": "2026-05-12T15:30:00+08:00",
            "source_id": "U10001",
            "amount": 128.0,
            "transaction_type": "payment",
        },
    )

    assert response.status_code == 422
    assert response.json()["code"] == 40001


def test_seeded_transactions_reviews_graph_and_models_are_queryable(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)

    transactions = client.get("/api/v1/transactions", params={"page_size": 10}).json()["data"]
    assert transactions["total"] > 0
    first_transaction_id = transactions["items"][0]["transaction_id"]

    detail = client.get(f"/api/v1/transactions/{first_transaction_id}")
    assert detail.status_code == 200
    detail_data = detail.json()["data"]
    assert detail_data["score"]["model_version"] == "hgt_cuda_20260502_v2"
    assert isinstance(detail_data["rule_hits"], list)

    graph = client.get(f"/api/v1/graph/transactions/{first_transaction_id}")
    assert graph.status_code == 200
    graph_data = graph.json()["data"]
    assert graph_data["nodes"]
    assert graph_data["edges"]
    assert graph_data["risk_paths"]

    models = client.get("/api/v1/models/compare")
    assert models.status_code == 200
    names = [item["model_name"] for item in models.json()["data"]]
    assert "HGT/CUDA 当前最佳" in names
    assert "旧图时序基线" in names


def test_graph_query_recursively_expands_second_and_third_degree_relations(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    root_id = "T_GRAPH_ROOT_001"
    second_id = "T_GRAPH_SECOND_001"
    third_id = "T_GRAPH_THIRD_001"
    shared_device = "DEV_RISK_CHAIN_001"
    bridge_source = "U_GRAPH_BRIDGE"

    samples = [
        {
            "transaction_id": root_id,
            "event_time": "2026-05-12T15:30:00+08:00",
            "source_id": "U_GRAPH_ROOT",
            "dest_id": "M_GRAPH_ROOT",
            "card_id": "CARD_GRAPH_ROOT",
            "device_id": shared_device,
            "email_domain": "root.graph.test",
            "amount": 5000.0,
            "transaction_type": "wallet_transfer",
        },
        {
            "transaction_id": second_id,
            "event_time": "2026-05-12T15:31:00+08:00",
            "source_id": bridge_source,
            "dest_id": "M_GRAPH_SECOND",
            "card_id": "CARD_GRAPH_SECOND",
            "device_id": shared_device,
            "email_domain": "second.graph.test",
            "amount": 300.0,
            "transaction_type": "payment",
        },
        {
            "transaction_id": third_id,
            "event_time": "2026-05-12T15:32:00+08:00",
            "source_id": bridge_source,
            "dest_id": "M_GRAPH_THIRD",
            "card_id": "CARD_GRAPH_THIRD",
            "device_id": "DEV_GRAPH_THIRD",
            "email_domain": "third.graph.test",
            "amount": 120.0,
            "transaction_type": "payment",
        },
    ]

    for sample in samples:
        response = client.post("/api/v1/transactions/score", json=sample)
        assert response.status_code == 200

    depth_one = client.get(f"/api/v1/graph/transactions/{root_id}", params={"depth": 1, "max_nodes": 80}).json()["data"]
    depth_two = client.get(f"/api/v1/graph/transactions/{root_id}", params={"depth": 2, "max_nodes": 80}).json()["data"]
    depth_three = client.get(f"/api/v1/graph/transactions/{root_id}", params={"depth": 3, "max_nodes": 80}).json()["data"]

    depth_one_ids = {node["entity_id"] for node in depth_one["nodes"]}
    depth_two_ids = {node["entity_id"] for node in depth_two["nodes"]}
    depth_three_ids = {node["entity_id"] for node in depth_three["nodes"]}

    assert second_id not in depth_one_ids
    assert third_id not in depth_one_ids
    assert second_id in depth_two_ids
    assert third_id not in depth_two_ids
    assert third_id in depth_three_ids

    node_ids = {node["id"] for node in depth_three["nodes"]}
    assert all(edge["source"] in node_ids and edge["target"] in node_ids for edge in depth_three["edges"])
    assert all("label" in edge and edge["label"] for edge in depth_three["edges"])
    assert any(third_id in path["path"] for path in depth_three["risk_paths"])


def test_review_decision_changes_medium_risk_task_to_allow(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    reviews = client.get("/api/v1/reviews", params={"page_size": 10}).json()["data"]["items"]
    assert reviews
    review_id = reviews[0]["review_id"]

    response = client.post(
        f"/api/v1/reviews/{review_id}/decision",
        json={"review_result": "pass", "review_comment": "核验交易信息正常，予以放行"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["review_status"] == "已通过"
    assert data["review_result"] == "pass"
    assert data["final_action"] == "allow"


def test_rule_simulator_and_replay_task_start(tmp_path, monkeypatch) -> None:
    client = make_client(tmp_path, monkeypatch)
    sample = {
        "transaction_id": "T_SIM_001",
        "event_time": "2026-05-12T15:30:00+08:00",
        "source_id": "U20001",
        "dest_id": "M90001",
        "card_id": "CARD998",
        "device_id": "DEV_RISK_999",
        "email_domain": "tempmail.test",
        "amount": 5000.0,
        "transaction_type": "wallet_transfer",
    }

    simulation = client.post("/api/v1/rules/simulate", json=sample)
    assert simulation.status_code == 200
    sim_data = simulation.json()["data"]
    assert sim_data["risk_level"] == "high"
    assert sim_data["action"] == "block"
    assert sim_data["hit_rules"]

    task = client.post(
        "/api/v1/replay-tasks",
        json={
            "file_path": "data/model_artifacts/hgt_cuda_20260502_v2/scores.csv",
            "replay_speed": 20,
            "limit": 25,
            "model_version": "hgt_cuda_20260502_v2",
        },
    )
    assert task.status_code == 200
    task_id = task.json()["data"]["task_id"]

    started = client.post(f"/api/v1/replay-tasks/{task_id}/start")
    assert started.status_code == 200
    assert started.json()["data"]["status"] == "已完成"

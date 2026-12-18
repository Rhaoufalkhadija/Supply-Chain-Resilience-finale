"""Tests d'intégration Backend Flask + 4 Agents + LangGraph."""

import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "outputs"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import create_app


@pytest.fixture()
def client(monkeypatch):
    db_file = Path(__file__).resolve().parent / "_test_supply_chain.db"
    if db_file.exists():
        db_file.unlink()
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    from backend.app.config import Config

    monkeypatch.setattr(Config, "DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    app = create_app({"TESTING": True})
    yield app.test_client()
    if db_file.exists():
        try:
            db_file.unlink()
        except OSError:
            pass


def test_health_and_dashboard(client):
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.get_json()["status"] == "ok"

    r_dash = client.get("/api/dashboard/summary")
    assert r_dash.status_code == 200
    data = r_dash.get_json()
    assert data["kpis"]["forecasted_demand"]["value"] == pytest.approx(22951.99, abs=0.1)
    assert data["kpis"]["detected_maritime_signals"]["value"] == 8850
    assert len(data["charts"]["demand_evolution"]) == 28


def test_maritime_endpoints(client):
    r_sum = client.get("/api/maritime/summary")
    assert r_sum.status_code == 200
    assert r_sum.get_json()["metrics"]["waiting_sequence_count"] == 8850

    r_sig = client.get("/api/maritime/signals?category=at_anchor&page_size=10")
    assert r_sig.status_code == 200
    sig_data = r_sig.get_json()
    assert sig_data["total"] == 2000
    assert len(sig_data["items"]) == 10

    r_anom = client.get("/api/maritime/anomalies?page_size=5")
    assert r_anom.status_code == 200
    assert r_anom.get_json()["total"] == 66364

    r_map = client.get("/api/maritime/map?limit=50")
    assert r_map.status_code == 200
    assert r_map.get_json()["count"] <= 50


def test_forecast_endpoints_without_joblib(client):
    r_ov = client.get("/api/forecast/overview")
    assert r_ov.status_code == 200
    ov = r_ov.get_json()
    assert ov["metadata"]["series_count"] == 600
    assert ov["runtime_status"]["forecasts_available"] is True

    r_prod = client.get("/api/forecast/products?category=FOODS&page_size=5")
    assert r_prod.status_code == 200
    items = r_prod.get_json()["items"]
    assert len(items) == 5

    sid = items[0]["series_id"]
    r_det = client.get(f"/api/forecast/{sid}?horizon=14")
    assert r_det.status_code == 200
    assert len(r_det.get_json()["forecasts"]) == 14


def test_missing_heavy_files_explicit_errors(client):
    # Agent 1 réexécution amont sans cleaned_ais.csv
    r1 = client.post("/api/agents/agent1/run")
    assert r1.status_code == 424
    assert "cleaned_ais.csv" in r1.get_json()["error"]

    # Agent 2 exécution modèle sans random_forest_final.joblib
    r2 = client.post("/api/agents/agent2/run")
    assert r2.status_code == 424
    assert "random_forest_final.joblib" in r2.get_json()["error"]


def test_simulation_native_and_custom_override(client):
    # Validation entrée invalide
    r_bad = client.post("/api/simulation/run", json={"scenario": "unknown"})
    assert r_bad.status_code == 400

    # Simulation réelle SimPy avec hypothèses natives sur FOODS
    r_nat = client.post(
        "/api/simulation/run",
        json={"scenario": "ais", "cat_id": "FOODS", "n_runs": 30},
    )
    assert r_nat.status_code == 201
    nat = r_nat.get_json()
    assert nat["parameters"]["assumptions_mode"] == "native_agent3"
    assert nat["total_series_simulated"] == 200
    assert len(nat["stock_paths"]) == 28

    # Simulation personnalisée (retard 14j, stock 500 sur une série)
    r_cust = client.post(
        "/api/simulation/run",
        json={
            "scenario": "custom",
            "delay_days": 14,
            "series_id": "FOODS_3_191_WI_2_evaluation",
            "n_runs": 30,
            "initial_stock_override": 500,
        },
    )
    assert r_cust.status_code == 201
    cust = r_cust.get_json()
    assert cust["parameters"]["assumptions_mode"] == "custom_override"
    assert cust["parameters"]["simulated_initial_stock_total"] == pytest.approx(500.0)

    r_get = client.get(f"/api/simulation/{cust['simulation_id']}")
    assert r_get.status_code == 200


def test_recommendations_simulate_and_validate(client):
    r_list = client.get("/api/recommendations?action_only=true&page_size=5")
    assert r_list.status_code == 200
    recs = r_list.get_json()
    official = json.loads((OUTPUTS / "agent4" / "agent4_recommendations.json").read_text(encoding="utf-8"))
    assert recs["summary"]["n_series_with_action"] == official["summary"]["n_series_with_action"]
    first = recs["items"][0]

    r_sim = client.post(
        "/api/recommendations/simulate",
        json={
            "option_id": first["recommended_option"],
            "series_id": first["series_id"],
            "n_runs": 30,
        },
    )
    assert r_sim.status_code == 200
    sim = r_sim.get_json()
    assert sim["option"]["id"] == first["recommended_option"]
    assert "before" in sim and "after" in sim

    r_val = client.post(
        f"/api/recommendations/{first['series_id']}/validate",
        json={"option_id": first["recommended_option"], "notes": "Test pytest"},
    )
    assert r_val.status_code == 201
    assert r_val.get_json()["status"] == "validated"


def test_risks_and_data_sources(client):
    r_risks = client.get("/api/risks?severity=Élevé&page_size=10")
    assert r_risks.status_code == 200
    assert r_risks.get_json()["total"] > 0

    r_ds = client.get("/api/data-sources")
    assert r_ds.status_code == 200
    ds = r_ds.get_json()
    assert ds["summary"]["available_count"] >= 10
    assert ds["summary"]["missing_count"] >= 1


def test_langgraph_workflow_end_to_end(client):
    r_start = client.post(
        "/api/workflow/run",
        json={"scenario": "ais", "n_runs": 30, "service_target": 0.97, "write": False},
    )
    assert r_start.status_code == 202
    run_id = r_start.get_json()["run_id"]

    status_data = None
    for _ in range(60):
        r_st = client.get(f"/api/workflow/{run_id}/status")
        assert r_st.status_code == 200
        status_data = r_st.get_json()
        if status_data["status"] in ("completed", "failed"):
            break
        time.sleep(0.5)

    assert status_data is not None
    assert status_data["status"] == "completed", f"Workflow failed: {status_data.get('error')}"
    assert status_data["steps"]["agent1"]["status"] == "completed"
    assert status_data["steps"]["agent2"]["status"] == "completed"
    assert status_data["steps"]["agent3"]["status"] == "completed"
    assert status_data["steps"]["agent4"]["status"] == "completed"
    assert status_data["result_summary"]["agent3_metrics"]["n_series"] == 600

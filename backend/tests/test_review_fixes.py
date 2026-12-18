"""Tests ajoutés lors de la revue : exactitude des KPI, cohérence avec les agents, workflow, erreurs HTTP.

Ces tests vérifient que ce que l'application AFFICHE provient bien des agents (et non d'une estimation).
"""

import hashlib
import json
import sys
import time
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import create_app
from src.agent3 import config as cfg3

OUT = ROOT / "outputs"
OFFICIAL_FILES = [
    OUT / "agent3" / "agent3_rupture_signals.json",
    OUT / "agent4" / "agent4_recommendations.json",
    OUT / "agent4" / "option_evaluations.csv",
]


@pytest.fixture()
def client(monkeypatch):
    db_file = Path(__file__).resolve().parent / "_test_review.db"
    if db_file.exists():
        db_file.unlink()
    from backend.app.config import Config

    monkeypatch.setattr(Config, "DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    app = create_app({"TESTING": True})
    yield app.test_client()
    if db_file.exists():
        try:
            db_file.unlink()
        except OSError:
            pass


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


# ----------------------------------------------------------------------
# Erreurs HTTP
# ----------------------------------------------------------------------
def test_unknown_route_and_wrong_method_are_not_500(client):
    r = client.get("/api/route-inexistante")
    assert r.status_code == 404 and r.get_json()["code"] == "NOT_FOUND"
    r = client.post("/api/health")
    assert r.status_code == 405 and r.get_json()["code"] == "METHOD_NOT_ALLOWED"


def test_frontend_routes_are_served_by_flask(client):
    for path in ("/", "/risks", "/simulation"):
        assert client.get(path).status_code == 200


# ----------------------------------------------------------------------
# KPI du tableau de bord = sorties des agents
# ----------------------------------------------------------------------
def test_dashboard_kpis_match_agent_outputs(client):
    a3 = _load(OUT / "agent3" / "agent3_rupture_signals.json")["metrics"]
    a4 = _load(OUT / "agent4" / "agent4_recommendations.json")["summary"]
    kpis = client.get("/api/dashboard/summary").get_json()["kpis"]
    assert kpis["active_risks"]["value"] == a4["n_series_analysed"]
    assert kpis["active_risks"]["high_or_critical"] == a3["n_series_high_or_critical"]
    assert kpis["active_recommendations"]["value"] == a4["n_series_with_action"]
    assert kpis["potential_stockouts"]["value"] == pytest.approx(a3["expected_lost_units"], abs=0.1)
    assert kpis["potential_stockouts"]["revenue_at_risk"] == pytest.approx(a3["expected_revenue_at_risk"], abs=0.01)


def test_dashboard_stock_curve_is_a_real_simpy_simulation(client):
    """Régression : la courbe « scénario » n'est plus nominal x taux de service (valeur fabriquée)."""
    charts = client.get("/api/dashboard/summary").get_json()["charts"]
    assert "SimPy" in charts["stock_evolution_source"] and "Projection" not in charts["stock_evolution_source"]
    curve = charts["stock_evolution"]
    assert len(curve) == 28
    assert {"nominal_mean", "scenario_mean", "scenario_p10", "scenario_p90"} <= set(curve[0])
    assert all(p["scenario_p10"] <= p["scenario_p50"] <= p["scenario_p90"] for p in curve)
    # le scénario (retards) ne peut pas faire mieux que le nominal en moyenne cumulée
    assert sum(p["scenario_mean"] for p in curve) <= sum(p["nominal_mean"] for p in curve) + 1e-6
    # preuve que ce n'est pas une mise à l'échelle constante du nominal
    ratios = {round(p["scenario_mean"] / p["nominal_mean"], 4) for p in curve if p["nominal_mean"] > 0}
    assert len(ratios) > 3


# ----------------------------------------------------------------------
# Risques : seuils identiques à ceux de l'Agent 3
# ----------------------------------------------------------------------
def test_risk_matrix_uses_agent3_thresholds_and_counts(client):
    a3 = _load(OUT / "agent3" / "agent3_rupture_signals.json")["metrics"]["risk_distribution"]
    r = client.get("/api/risks?page_size=1").get_json()
    assert r["counts_by_severity"] == a3, "les comptes par niveau doivent être ceux de l'Agent 3"
    assert [(t["level"], t["max"]) for t in r["risk_thresholds"]] == [
        (lvl, min(up, 1.0)) for up, lvl in cfg3.RISK_THRESHOLDS]
    by_band = {k.split(" ")[0]: sum(v.values()) for k, v in r["risk_matrix"]["cells"].items()}
    assert by_band == a3
    assert r["counts_by_source"]["agent1"]["Critique"] > 0        # événements AIS comptés à part


# ----------------------------------------------------------------------
# Les simulations de l'application = résultats des agents
# ----------------------------------------------------------------------
def test_simulation_endpoint_reproduces_agent3_for_a_category(client):
    official = _load(OUT / "agent3" / "agent3_rupture_signals.json")
    run = official["source"]["run"]
    r = client.post("/api/simulation/run", json={"scenario": "ais", "cat_id": "HOBBIES", "n_runs": run["n_runs"]})
    assert r.status_code == 201
    metrics = r.get_json()["metrics"]
    foods = [s for s in official["stockout_signals"] if s["cat_id"] == "HOBBIES"]
    assert metrics["n_series"] == len(foods)
    assert metrics["mean_p_stockout"] == pytest.approx(sum(s["p_stockout"] for s in foods) / len(foods), abs=1e-4)
    assert metrics["expected_lost_units"] == pytest.approx(sum(s["lost_units_mean"] for s in foods), abs=1e-2)


def test_strategy_simulation_matches_agent4_evaluation(client):
    rec = _load(OUT / "agent4" / "agent4_recommendations.json")
    n_runs = rec["source"]["n_runs"]
    ev = pd.read_csv(OUT / "agent4" / "option_evaluations.csv")
    sid = rec["recommendations"][0]["series_id"]
    for option in ("S1_stock_4j", "S2_alt_8j"):
        r = client.post("/api/recommendations/simulate",
                        json={"series_id": sid, "option_id": option, "scenario": "ais", "n_runs": n_runs})
        assert r.status_code == 200
        out = r.get_json()
        row = ev[(ev.series_id == sid) & (ev.option_id == option)].iloc[0]
        assert out["after"]["fill_rate"] == pytest.approx(row.fill_rate, abs=1e-6)
        assert out["after"]["cost_total"] == pytest.approx(row.cost_total, abs=1e-4)


def test_validation_requires_known_series_and_option(client):
    sid = _load(OUT / "agent4" / "agent4_recommendations.json")["recommendations"][0]["series_id"]
    assert client.post(f"/api/recommendations/{sid}/validate", json={"notes": "ok"}).status_code == 201
    assert client.post("/api/recommendations/SERIE_INCONNUE/validate", json={"option_id": "S1_stock_2j"}).status_code == 404
    assert client.post(f"/api/recommendations/{sid}/validate", json={"option_id": "S9"}).status_code == 400
    items = client.get("/api/recommendations?search=" + sid).get_json()["items"]
    assert items and items[0]["validated"] is True


# ----------------------------------------------------------------------
# Workflow LangGraph : n'écrase pas les sorties officielles et s'exécute en série
# ----------------------------------------------------------------------
def _wait(client, run_id, timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = client.get(f"/api/workflow/{run_id}/status").get_json()
        if st["status"] in ("completed", "failed"):
            return st
        time.sleep(1)
    raise AssertionError("workflow trop long")


def test_workflow_keeps_official_outputs_and_runs_are_serialized(client):
    before = {str(p): _md5(p) for p in OFFICIAL_FILES}
    ids = [client.post("/api/workflow/run", json={"scenario": "ais", "n_runs": 20}).get_json()["run_id"]
           for _ in range(2)]                                   # deux lancements simultanés
    results = [_wait(client, i) for i in ids]
    assert [r["status"] for r in results] == ["completed", "completed"]
    for r in results:
        assert all(r["steps"][s]["status"] == "completed" for s in ("agent1", "agent2", "agent3", "agent4", "report"))
        assert r["result_summary"]["agent3_metrics"]["n_series"] == 600
        assert "Rapport de recommandations" in r["report_md"]
    assert {str(p): _md5(p) for p in OFFICIAL_FILES} == before, "le workflow web ne doit pas écraser les sorties officielles"


def test_run_agent4_button_executes_the_real_optimizer(client):
    r = client.post("/api/agents/agent4/run")
    assert r.status_code == 200
    out = r.get_json()
    assert out["status"] == "completed" and out["summary"]["n_series_analysed"] > 0
    assert out["summary"]["expected_lost_units_after"] <= out["summary"]["expected_lost_units_before"]

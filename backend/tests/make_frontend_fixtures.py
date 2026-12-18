"""Génère frontend/src/__tests__/fixtures.json à partir des VRAIES réponses de l'API Flask.

    python backend/tests/make_frontend_fixtures.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app import create_app  # noqa: E402

app = create_app({"TESTING": True})
c = app.test_client()


def get(path):
    r = c.get(path)
    assert r.status_code == 200, (path, r.status_code, r.data[:200])
    return r.get_json()


rec = get("/api/recommendations?page_size=5")
sid = rec["items"][0]["series_id"]
sim = c.post("/api/simulation/run", json={"scenario": "ais", "cat_id": "FOODS", "n_runs": 20})
assert sim.status_code == 201
sim_id = sim.get_json()["simulation_id"] if "simulation_id" in sim.get_json() else sim.get_json().get("id")
strat = c.post("/api/recommendations/simulate", json={"series_id": sid, "option_id": "S2_alt_8j", "n_runs": 50})
assert strat.status_code == 200
products = get("/api/forecast/products?page_size=25")
fid = products["items"][0]["series_id"]

fixtures = {
    "fetchHealth": get("/api/health"),
    "fetchDashboardSummary": get("/api/dashboard/summary"),
    "fetchMaritimeSummary": get("/api/maritime/summary"),
    "fetchMaritimeSignals": get("/api/maritime/signals?category=at_anchor&page_size=25"),
    "fetchMaritimeAnomalies": get("/api/maritime/anomalies?method=ml&page_size=25"),
    "fetchMaritimeCongestion": get("/api/maritime/congestion"),
    "fetchMaritimeMap": get("/api/maritime/map?limit=50"),
    "fetchForecastOverview": get("/api/forecast/overview"),
    "fetchForecastProducts": products,
    "fetchProductForecast": get(f"/api/forecast/{fid}?horizon=28"),
    "fetchInventorySummary": get("/api/inventory/summary"),
    "runSimulation": sim.get_json(),
    "fetchSimulationHistory": get("/api/simulation/history?limit=15"),
    "fetchSimulationById": sim.get_json(),
    "fetchRisks": get("/api/risks?page_size=25"),
    "fetchRecommendations": rec,
    "simulateStrategy": strat.get_json(),
    "validateStrategy": {"status": "validated"},
    "fetchAgentsStatus": get("/api/agents/status"),
    "fetchAgentsLogs": get("/api/agents/logs?limit=40"),
    "fetchWorkflowHistory": get("/api/workflow/history?limit=15"),
    "fetchWorkflowGraph": get("/api/workflow/graph"),
    "fetchDataSources": get("/api/data-sources"),
}
out = ROOT / "frontend" / "src" / "__tests__" / "fixtures.json"
out.write_text(json.dumps(fixtures, ensure_ascii=False), encoding="utf-8")
print("fixtures écrites :", out, f"({out.stat().st_size // 1024} Ko)")

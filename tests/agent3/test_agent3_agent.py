"""Test d'intégration de l'orchestrateur Agent 3 (petit échantillon)."""

import json

import pytest

from src.agent3.agent import RuptureSimulatorAgent
from src.agent3.signal_generator import validate_payload


@pytest.fixture(scope="module")
def agent():
    a = RuptureSimulatorAgent().initialize()
    a.specs = a.specs[:30]
    a.table = a.table.head(30)
    return a


def test_run_produces_valid_contract(agent, tmp_path):
    out = tmp_path / "agent3.json"
    payload = agent.run(scenario="ais", n_runs=30, output_path=out, write=False)
    assert validate_payload(payload)
    assert len(payload["stockout_signals"]) == 30
    assert payload["metrics"]["n_series"] == 30
    assert payload["source"]["scenario"]["spec"]["kind"] == "ais"
    json.dumps(payload)  # sérialisable


def test_disruption_increases_risk_vs_baseline(agent):
    p = agent.run(delay_days=7, n_runs=30, write=False)
    m = p["metrics"]
    assert m["mean_p_stockout"] > m["mean_p_stockout_baseline"]
    assert m["expected_lost_units"] > m["expected_lost_units_baseline"]


def test_nominal_scenario_matches_baseline(agent):
    p = agent.run(scenario="nominal", n_runs=30, write=False)
    assert abs(p["metrics"]["mean_p_stockout"] - p["metrics"]["mean_p_stockout_baseline"]) < 1e-9

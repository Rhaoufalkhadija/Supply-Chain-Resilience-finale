"""Tests de l'Agent 4 : coûts, optimiseur, évaluation, agent complet."""

import numpy as np
import pandas as pd
import pytest

from src.agent3.agent import RuptureSimulatorAgent
from src.agent4 import config as cfg
from src.agent4.agent import ContingencyOptimizerAgent
from src.agent4.costs import compute_costs
from src.agent4.optimizer import best_global, compare_uniform, select_recommendations


def fake_evals():
    """Deux séries x trois options, valeurs construites à la main."""
    rows = []
    def add(sid, oid, fam, fill, cost, strat=0.0):
        rows.append({"series_id": sid, "option_id": oid, "family": fam,
                     "family_label": fam, "option_label": oid, "fill_rate": fill,
                     "p_stockout": 1 - fill, "lost_units_mean": 10 * (1 - fill),
                     "cost_total": cost, "cost_strategy": strat, "cost_holding": 0.0,
                     "cost_stockout": cost - strat, "lost_matrix_total": 10 * (1 - fill),
                     "demand_matrix_total": 10.0})
    # A : le plus cher atteint la cible, le moyen aussi mais moins cher
    add("A", "S0", "S0", 0.90, 10.0)
    add("A", "S1", "S1", 0.98, 8.0, 1.0)
    add("A", "S2", "S2", 0.99, 9.0, 3.0)
    # B : déjà au-dessus de la cible, gain marginal -> aucune action
    add("B", "S0", "S0", 0.98, 5.0)
    add("B", "S1", "S1", 0.99, 4.95, 0.5)
    add("B", "S2", "S2", 0.99, 7.0, 3.0)
    return pd.DataFrame(rows)


def test_select_cheapest_feasible_option():
    recs = select_recommendations(fake_evals(), target=0.97).set_index("series_id")
    assert recs.loc["A", "recommended_option"] == "S1"
    assert recs.loc["A", "gain"] == pytest.approx(2.0)
    assert recs.loc["A", "target_met"]


def test_marginal_gain_keeps_no_action():
    recs = select_recommendations(fake_evals(), target=0.97).set_index("series_id")
    assert recs.loc["B", "recommended_option"] == "S0"
    assert recs.loc["B", "gain"] == 0.0


def test_unreachable_target_picks_best_service():
    ev = fake_evals()
    recs = select_recommendations(ev, target=0.999).set_index("series_id")
    assert not recs.loc["A", "target_met"]
    assert recs.loc["A", "recommended_option"] == "S2"   # meilleur taux de service


def test_compare_uniform_and_best_global():
    comp = compare_uniform(fake_evals(), target=0.97)
    assert set(comp["option_id"]) == {"S0", "S1", "S2"}
    best = best_global(comp, target=0.97)
    assert best["option_id"] == "S1"


def test_compute_costs_components():
    summary = pd.DataFrame([{"series_id": "X", "hold_unit_days_mean": 365.0,
                             "lost_units_mean": 2.0, "pipeline_units": 10.0,
                             "window_units_mean": 5.0, "emergency_units": 4.0}])
    table = pd.DataFrame([{"series_id": "X", "sell_price": 10.0, "unit_cost": 6.0}])
    opt = {"id": "T", "premium_pipeline": 0.1, "premium_window": 0.2,
           "premium_emergency": 0.5, "fixed_cost": 1.0}
    c = compute_costs(summary, table, opt).iloc[0]
    assert c["cost_holding"] == pytest.approx(365 * 0.25 / 365 * 6)
    assert c["cost_stockout"] == pytest.approx(2 * 4 * 1.5)
    assert c["cost_strategy"] == pytest.approx(6 * (1 + 1 + 2) + 1)
    assert c["cost_total"] == pytest.approx(c["cost_holding"] + c["cost_stockout"] + c["cost_strategy"])


def test_catalogue_is_consistent():
    ids = [o["id"] for o in cfg.OPTIONS]
    assert ids[0] == "S0" and len(ids) == len(set(ids))
    assert {o["family"] for o in cfg.OPTIONS} == {"S0", "S1", "S2", "S3", "S4"}


@pytest.fixture(scope="module")
def small_run():
    a3 = RuptureSimulatorAgent().initialize()
    p3 = a3.run(delay_days=7, n_runs=25, write=False)
    a4 = ContingencyOptimizerAgent(upstream=a3)
    p4 = a4.run(agent3_payload=p3, write=False)
    return p3, p4, a4


def test_agent4_baseline_equals_agent3(small_run):
    """Les nombres aléatoires communs garantissent la cohérence 3 <-> 4."""
    p3, _, a4 = small_run
    base = a4.evals[a4.evals["option_id"] == "S0"].set_index("series_id")
    sig = {s["series_id"]: s for s in p3["stockout_signals"]}
    for sid in list(base.index)[:25]:
        assert base.loc[sid, "p_stockout"] == pytest.approx(sig[sid]["p_stockout"], abs=1e-5)
        assert base.loc[sid, "fill_rate"] == pytest.approx(sig[sid]["fill_rate"], abs=1e-5)


def test_agent4_recommendations_improve_service(small_run):
    _, p4, _ = small_run
    s = p4["summary"]
    assert s["n_series_analysed"] > 0
    assert s["expected_lost_units_after"] <= s["expected_lost_units_before"]
    assert s["n_target_met_after"] >= s["n_target_met_before"]
    for r in p4["recommendations"]:
        assert r["fill_rate_after"] >= r["fill_rate_before"] - 1e-9


def test_agent4_report_is_written_in_french(small_run):
    a4 = small_run[2]
    assert "Rapport de recommandations" in a4.report
    assert "Comparaison des stratégies" in a4.report

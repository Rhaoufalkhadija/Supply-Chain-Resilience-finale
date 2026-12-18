"""Tests de l'Agent 3 : retard AIS, simulateur SimPy, contrat JSON."""

import numpy as np
import pytest

from src.agent3 import config as cfg
from src.agent3.data_loading import (
    SERIES_COLUMNS, build_series_table, load_agent1_signals,
    load_agent2_forecasts, load_series_prices, reconcile_forecasts,
)
from src.agent3.delay_model import DelayModel
from src.agent3.risk_metrics import classify_risk, day_to_date
from src.agent3.signal_generator import validate_payload
from src.agent3.simulator import (
    Intervention, SeriesSpec, build_specs, generate_demand, run_monte_carlo,
    simulate_run,
)


@pytest.fixture(scope="module")
def context():
    a1 = load_agent1_signals()
    fc, meta = load_agent2_forecasts()
    prices = load_series_prices(fc[SERIES_COLUMNS].drop_duplicates("series_id"))
    table, dates = build_series_table(fc, prices)
    return a1, fc, meta, table, dates


def make_spec(mu=1.0, T=28):
    return SeriesSpec("X", np.full(T, mu), mu, s=10, S=16, on_hand0=6,
                      pipeline_qty=10, pipeline_day=4, lead_time=7)


# ---------------- données et retard ----------------
def test_forecasts_reconcile(context):
    _, fc, meta, _, _ = context
    assert reconcile_forecasts(fc, meta) < 0.05
    assert fc["series_id"].nunique() == 600


def test_series_table_has_prices(context):
    table = context[3]
    assert table["sell_price"].notna().all() and (table["sell_price"] > 0).all()
    assert len(table["mu"].iloc[0]) == cfg.HORIZON_DAYS


def test_delay_model_from_agent1(context):
    dm = DelayModel.from_agent1_payload(context[0])
    expected = sum(1 for s in context[0]["waiting_signals"]
                   if s["waiting_category"] == "at_anchor")
    assert expected > 0 and dm.info["n_waits"] == expected
    assert 0.5 < dm.info["median_days"] < 1.2
    rng = np.random.default_rng(0)
    assert (dm.sample("nominal", 50, rng) == 0).all()
    assert (dm.sample("stress_7j", 50, rng) == 7.0).all()
    ais = dm.sample("ais", 2000, rng)
    tail = dm.sample("ais_pire", 2000, rng)
    assert ais.min() > 0 and tail.mean() > ais.mean()


def test_unknown_scenario_kind_raises(context):
    dm = DelayModel.from_agent1_payload(context[0])
    with pytest.raises(ValueError):
        dm.sample({"kind": "inconnu"}, 5, np.random.default_rng(0))


# ---------------- simulateur ----------------
def test_demand_is_reproducible():
    spec = make_spec()
    a = generate_demand(spec, 3, 10, seed=1)
    b = generate_demand(spec, 3, 10, seed=1)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, generate_demand(spec, 4, 10, seed=1))


def test_no_stockout_with_ample_stock():
    spec = make_spec(mu=1.0)
    spec.on_hand0 = 1000
    res = simulate_run(spec, np.ones(28), delay=5.0)
    assert res["lost"] == 0 and np.isnan(res["first"])


def test_delayed_shipment_causes_stockout():
    spec = make_spec(mu=2.0)
    dem = np.full(28, 2.0)
    ok = simulate_run(spec, dem, delay=0.0)
    late = simulate_run(spec, dem, delay=10.0)
    assert late["lost"] > ok["lost"]
    assert late["first"] >= 1


def test_zero_stock_loses_first_day_demand():
    spec = make_spec(mu=2.0)
    spec.on_hand0 = 0
    res = simulate_run(spec, np.full(28, 2.0), delay=0.0)
    assert res["first"] == 1


def test_emergency_order_reduces_losses():
    spec = make_spec(mu=2.0)
    dem = np.full(28, 2.0)
    base = simulate_run(spec, dem, delay=10.0)
    iv = Intervention(emergency_days=6, emergency_lead=2, emergency_delay_factor=0.0)
    help_ = simulate_run(spec, dem, delay=10.0, iv=iv)
    assert help_["lost"] < base["lost"] and help_["em_units"] == 12


def test_stock_path_is_recorded_and_nonnegative():
    res = simulate_run(make_spec(), np.ones(28), delay=2.0, record_path=True)
    assert res["path"].shape == (28,) and (res["path"] >= 0).all()


def test_monte_carlo_is_deterministic_and_monotone_in_delay(context):
    specs = build_specs(context[3].head(15))
    r0 = run_monte_carlo(specs, np.zeros(40), seed=7)
    r0b = run_monte_carlo(specs, np.zeros(40), seed=7)
    r7 = run_monte_carlo(specs, np.full(40, 7.0), seed=7)
    assert r0.summary["p_stockout"].equals(r0b.summary["p_stockout"])
    assert r7.summary["lost_units_mean"].sum() > r0.summary["lost_units_mean"].sum()
    assert ((r7.summary["fill_rate"] >= 0) & (r7.summary["fill_rate"] <= 1)).all()


def test_subset_keeps_same_demand(context):
    """Simuler un sous-ensemble avec series_index donne les mêmes résultats."""
    specs = build_specs(context[3].head(10))
    full = run_monte_carlo(specs, np.full(30, 3.0), seed=5).summary
    sub = run_monte_carlo([specs[4]], np.full(30, 3.0), seed=5, series_index=[4]).summary
    assert np.isclose(full.iloc[4]["lost_units_mean"], sub.iloc[0]["lost_units_mean"])


# ---------------- risque et contrat ----------------
def test_classify_risk_thresholds():
    assert classify_risk(0.0) == "Faible"
    assert classify_risk(0.249) == "Faible"
    assert classify_risk(0.25) == "Modéré"
    assert classify_risk(0.45) == "Modéré"
    assert classify_risk(0.50) == "Élevé"
    assert classify_risk(0.75) == "Critique"
    assert classify_risk(1.0) == "Critique"


def test_day_to_date(context):
    dates = context[4]
    assert day_to_date(1, dates) == "2016-05-23"
    assert day_to_date(28, dates) == "2016-06-19"
    assert day_to_date(float("nan"), dates) is None


def test_validate_payload_rejects_bad_probability():
    bad = {"schema_version": "1", "agent_id": "a", "generated_at_utc": "x",
           "source": {}, "metrics": {}, "limitations": [],
           "stockout_signals": [{"series_id": "s", "p_stockout": 1.5, "risk_level": "Faible"}]}
    with pytest.raises(ValueError):
        validate_payload(bad)


def test_chaque_journee_simulee_dure_exactement_un_jour():
    """Régression : stock 6, demande 2/j, livraison de 10 au jour 4,25 (aucune commande auto).

    Calcul manuel : 4, 2, 0, 0 | livraison | 8, 6, 4, 2, 0, 0. Si une journée durait plus
    d'un jour de temps simulé, la livraison arriverait « trop tôt » par rapport aux ventes.
    """
    spec = SeriesSpec("T", np.full(10, 2.0), 2.0, s=-1, S=-1, on_hand0=6,
                      pipeline_qty=10, pipeline_day=4.25, lead_time=7)
    res = simulate_run(spec, np.full(10, 2.0), delay=0.0, record_path=True)
    assert list(res["path"]) == [4, 2, 0, 0, 8, 6, 4, 2, 0, 0]
    assert res["first"] == 4 and res["lost"] == 4

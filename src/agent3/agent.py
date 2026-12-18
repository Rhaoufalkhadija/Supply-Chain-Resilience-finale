"""Orchestrateur de l'Agent 3 - Simulateur-Rupture."""

import logging

import numpy as np
import pandas as pd

from src.agent3 import config as cfg
from src.agent3.data_loading import (
    SERIES_COLUMNS, build_series_table, load_agent1_signals,
    load_agent2_forecasts, load_series_prices, reconcile_forecasts,
)
from src.agent3.delay_model import DelayModel
from src.agent3.risk_metrics import (
    build_signal_table, category_summary, portfolio_metrics,
)
from src.agent3.signal_generator import build_payload, validate_payload, write_payload
from src.agent3.simulator import build_specs, run_monte_carlo

logger = logging.getLogger(__name__)


class RuptureSimulatorAgent:
    """Prépare les entrées, simule le scénario et le nominal, produit le contrat."""

    def __init__(self):
        self.agent1 = None
        self.forecasts = None
        self.forecast_meta = None
        self.table = None
        self.dates = None
        self.specs = None
        self.delay_model = None
        self.result = None
        self.baseline = None
        self.signals = None
        self.run_context = None

    def initialize(self, agent1_path=None, agent2_json=None):
        self.agent1 = load_agent1_signals(agent1_path)
        self.forecasts, self.forecast_meta = load_agent2_forecasts(agent2_json)
        reconcile_forecasts(self.forecasts, self.forecast_meta)
        meta = self.forecasts[SERIES_COLUMNS].drop_duplicates("series_id")
        prices = load_series_prices(meta)
        self.table, self.dates = build_series_table(self.forecasts, prices)
        self.specs = build_specs(self.table)
        self.delay_model = DelayModel.from_agent1_payload(self.agent1)
        return self

    def _select(self, series_ids, category, horizon_days, lead_time_days,
                coverage_days, initial_stock_units):
        """Sélectionne le périmètre et construit les paramètres de simulation.

        Sans aucun paramètre, retourne exactement les spécifications par défaut.
        """
        customised = any(v is not None for v in (
            series_ids, category, horizon_days, lead_time_days, coverage_days,
            initial_stock_units))
        if not customised:
            return self.table, self.specs, list(range(len(self.specs))), self.dates
        mask = np.ones(len(self.table), dtype=bool)
        if category:
            mask &= (self.table["cat_id"] == category).to_numpy()
        if series_ids:
            mask &= self.table["series_id"].isin(list(series_ids)).to_numpy()
        index = [int(i) for i in np.flatnonzero(mask)]
        if not index:
            raise ValueError("Aucune série ne correspond au périmètre demandé.")
        table = self.table.iloc[index].reset_index(drop=True)
        horizon = int(horizon_days) if horizon_days else None
        if horizon is not None and not 1 <= horizon <= len(self.dates):
            raise ValueError(f"Horizon invalide : 1 à {len(self.dates)} jours.")
        specs = build_specs(table, horizon=horizon, lead_time=lead_time_days,
                            coverage_days=coverage_days,
                            on_hand_units=initial_stock_units)
        dates = self.dates[:horizon] if horizon else self.dates
        return table, specs, index, dates

    def run(self, scenario=None, delay_days=None, demand_multiplier=1.0,
            n_runs=None, seed=None, output_path=None, write=True,
            record_paths_for=(), series_ids=None, category=None,
            horizon_days=None, lead_time_days=None, coverage_days=None,
            initial_stock_units=None):
        """Simule le scénario. Les paramètres optionnels (périmètre, horizon,
        délai, stock initial) permettent de piloter l'agent depuis l'application ;
        leurs valeurs par défaut reproduisent le comportement historique."""
        if self.specs is None:
            self.initialize()
        table, specs, index, dates = self._select(
            series_ids, category, horizon_days, lead_time_days, coverage_days,
            initial_stock_units)
        n_runs = n_runs or cfg.N_RUNS_DEFAULT
        seed = cfg.RANDOM_SEED if seed is None else seed

        if delay_days is not None:
            scenario = {"kind": "fixed", "delay_days": float(delay_days),
                        "label": f"Retard fixe de {delay_days} jours"}
            scenario_name = "custom_fixed"
        else:
            scenario_name = scenario or cfg.DEFAULT_SCENARIO
            scenario = cfg.SCENARIOS[scenario_name]

        rng = np.random.default_rng(seed + 1)
        delays = self.delay_model.sample(scenario, n_runs, rng)

        logger.info("Agent 3 : simulation '%s' (%d séries x %d réplications)",
                    scenario_name, len(specs), n_runs)
        self.baseline = run_monte_carlo(specs, np.zeros(n_runs), seed=seed,
                                        demand_multiplier=demand_multiplier,
                                        series_index=index)
        self.result = run_monte_carlo(specs, delays, seed=seed,
                                      demand_multiplier=demand_multiplier,
                                      record_paths_for=record_paths_for,
                                      series_index=index)

        self.signals = build_signal_table(self.result.summary, self.baseline.summary,
                                          table, dates)
        metrics = portfolio_metrics(self.signals, self.result)
        categories = category_summary(self.signals)
        scenario_info = {"name": scenario_name, "spec": dict(scenario),
                         **self.delay_model.describe(scenario),
                         "demand_multiplier": demand_multiplier}
        run_info = {"n_runs": n_runs, "seed": seed, "engine": "SimPy",
                    "horizon_days": len(dates)}
        if index != list(range(len(self.specs))) or len(dates) != len(self.dates) \
                or lead_time_days is not None or coverage_days is not None:
            run_info["scope"] = {
                "n_series": len(specs), "category": category,
                "series_ids": list(series_ids) if series_ids else None,
                "lead_time_days": lead_time_days, "coverage_days": coverage_days,
                "custom_initial_stock": bool(initial_stock_units),
            }
        payload = build_payload(self.signals, metrics, categories, scenario_info,
                                run_info, self.agent1, self.forecast_meta)
        payload["source"]["forecast_end"] = pd.Timestamp(dates[-1]).strftime("%Y-%m-%d")
        validate_payload(payload)
        # Contexte conservé pour que l'Agent 4 rejoue exactement les mêmes aléas
        self.run_context = {
            "generated_at_utc": payload["generated_at_utc"], "specs": specs,
            "index": index, "table": table, "dates": dates, "delays": delays,
            "seed": seed, "demand_multiplier": demand_multiplier,
            "n_runs": n_runs, "scenario": dict(scenario)}
        if write:
            path = write_payload(payload, output_path)
            self.signals.drop(columns=["risk_rank"]).to_csv(cfg.AGENT3_SERIES_RISK_FILE, index=False)
            logger.info("Agent 3 : contrat écrit dans %s", path)
        return payload


def run_agent3(**kwargs):
    """Raccourci : initialise et exécute l'Agent 3."""
    return RuptureSimulatorAgent().initialize().run(**kwargs)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    out = run_agent3()
    m = out["metrics"]
    print("\n========== AGENT 3 SUMMARY ==========")
    print("Séries :", m["n_series"], "| Distribution :", m["risk_distribution"])
    print("Taux de service portefeuille : %.3f" % m["portfolio_fill_rate"])
    print("Sortie :", cfg.AGENT3_SIGNALS_FILE)

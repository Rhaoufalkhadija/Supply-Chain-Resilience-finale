"""Orchestrateur de l'Agent 4 - Optimiseur-Contingence."""

import json
import logging
from pathlib import Path

import numpy as np

from src.agent3 import config as cfg3
from src.agent3.agent import RuptureSimulatorAgent
from src.agent3.delay_model import DelayModel
from src.agent4 import config as cfg
from src.agent4.evaluator import evaluate_options
from src.agent4.optimizer import best_global, compare_uniform, select_recommendations
from src.agent4.reporting import (
    LIMITATIONS, _clean, build_report, build_summary, now_utc, write_outputs,
)

logger = logging.getLogger(__name__)


class ContingencyOptimizerAgent:
    """Lit le contrat de l'Agent 3, évalue les stratégies et recommande."""

    def __init__(self, upstream=None):
        # upstream : RuptureSimulatorAgent déjà initialisé (évite de recharger)
        self.upstream = upstream
        self.evals = None
        self.recommendations = None
        self.comparison = None
        self.payload = None
        self.report = None

    def run(self, agent3_payload=None, agent3_path=None, service_target=None,
            options=None, write=True, output_dir=None):
        target = cfg.SERVICE_TARGET if service_target is None else service_target
        if agent3_payload is None:
            path = Path(agent3_path or cfg.AGENT3_SIGNALS_FILE)
            if not path.exists():
                raise FileNotFoundError(f"Contrat Agent 3 introuvable : {path}")
            agent3_payload = json.loads(path.read_text(encoding="utf-8"))
        if self.upstream is None:
            self.upstream = RuptureSimulatorAgent().initialize()
        up = self.upstream

        run = agent3_payload["source"]["run"]
        scn = agent3_payload["source"]["scenario"]
        n_runs, seed = run["n_runs"], run["seed"]
        multiplier = scn.get("demand_multiplier", 1.0)

        # mêmes retards que l'Agent 3 (graine + 1, même scénario)
        delays = up.delay_model.sample(scn["spec"], n_runs, np.random.default_rng(seed + 1))

        # séries à analyser
        order = {lvl: i for i, lvl in enumerate(cfg3.RISK_ORDER)}
        min_rank = order[cfg.AT_RISK_MIN_LEVEL]
        at_risk = {s["series_id"] for s in agent3_payload["stockout_signals"]
                   if order[s["risk_level"]] >= min_rank}
        ctx = getattr(up, "run_context", None)
        if ctx and ctx.get("generated_at_utc") == agent3_payload["generated_at_utc"]:
            base_specs, base_index = ctx["specs"], ctx["index"]     # périmètre personnalisé
        else:
            base_specs, base_index = up.specs, list(range(len(up.specs)))
        pos = [k for k, sp in enumerate(base_specs) if sp.series_id in at_risk]
        idx = [base_index[k] for k in pos]
        specs = [base_specs[k] for k in pos]
        logger.info("Agent 4 : %d séries à optimiser, %d options",
                    len(specs), len(options or cfg.OPTIONS))

        self.evals = evaluate_options(specs, idx, delays, up.table, seed,
                                      demand_multiplier=multiplier, options=options)
        self.recommendations = select_recommendations(self.evals, target=target)
        self.comparison = compare_uniform(self.evals, target=target)
        best = best_global(self.comparison, target=target)

        meta = up.table[["series_id", "item_id", "cat_id", "store_id"]]
        recs = self.recommendations.merge(meta, on="series_id").sort_values(
            "gain", ascending=False)
        summary = build_summary(recs, self.comparison, best,
                                n_total=len(agent3_payload["stockout_signals"]),
                                evals_base=None)

        payload = {
            "schema_version": cfg.SCHEMA_VERSION,
            "agent_id": cfg.AGENT_ID,
            "generated_at_utc": now_utc(),
            "source": {
                "agent3_schema_version": agent3_payload["schema_version"],
                "agent3_generated_at_utc": agent3_payload["generated_at_utc"],
                "scenario": scn,
                "n_runs": n_runs, "seed": seed,
                "service_target": target,
                "at_risk_min_level": cfg.AT_RISK_MIN_LEVEL,
                "cost_model": {
                    "holding_rate_annual": cfg.HOLDING_RATE_ANNUAL,
                    "stockout_goodwill": cfg.STOCKOUT_GOODWILL,
                    "unit_cost_ratio": cfg3.UNIT_COST_RATIO,
                },
                "options": [{k: o[k] for k in ("id", "family", "family_label", "label")}
                            for o in (options or cfg.OPTIONS)],
            },
            "summary": summary,
            "strategy_comparison": self.comparison.to_dict(orient="records"),
            "recommendations": recs.to_dict(orient="records"),
            "limitations": LIMITATIONS,
            "integration_guidance": {
                "consumer": "Interface utilisateur / rapport final",
                "units": "u.m. = unité monétaire des prix de vente M5 (dollars).",
                "interpretation": "gain = coût espéré sans action - coût espéré avec l'action recommandée.",
            },
        }
        self.payload = _clean(payload)
        self.report = build_report(self.payload)
        if write:
            out = Path(output_dir) if output_dir else cfg.OUTPUT_DIR
            out.mkdir(parents=True, exist_ok=True)
            write_outputs(self.payload, self.report,
                          out / cfg.AGENT4_RECOMMENDATIONS_FILE.name,
                          out / cfg.REPORT_FILE.name)
            self.evals.drop(columns=["lost_matrix_total", "demand_matrix_total"]).to_csv(
                out / cfg.OPTION_EVALUATIONS_FILE.name, index=False)
            logger.info("Agent 4 : sorties écrites dans %s", out)
        return self.payload


def run_agent4(**kwargs):
    return ContingencyOptimizerAgent().run(**kwargs)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    out = run_agent4()
    s = out["summary"]
    print("\n========== AGENT 4 SUMMARY ==========")
    print("Séries analysées :", s["n_series_analysed"], "| actions :", s["n_series_with_action"])
    print("Familles :", s["recommended_families"])
    print("Unités perdues : %.0f -> %.0f" % (s["expected_lost_units_before"], s["expected_lost_units_after"]))
    print("Coût : %.0f -> %.0f (gain %.0f)" % (s["total_cost_before"], s["total_cost_after"], s["net_gain"]))
    print("Meilleure stratégie globale :", s["best_global_option"]["label"])

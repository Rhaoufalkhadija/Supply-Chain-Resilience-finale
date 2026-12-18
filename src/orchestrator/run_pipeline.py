"""Exécution en ligne de commande du pipeline complet.

    python -m src.orchestrator.run_pipeline --scenario ais
    python -m src.orchestrator.run_pipeline --delay-days 7 --n-runs 100
"""

import argparse
import json
import logging

from src.orchestrator.graph import run_pipeline
from src.orchestrator import PIPELINE_DIR


def main():
    ap = argparse.ArgumentParser(description="Pipeline multi-agents Supply Chain Resilience")
    ap.add_argument("--scenario", default="ais",
                    choices=["nominal", "ais", "ais_pire", "stress_7j"])
    ap.add_argument("--delay-days", type=float, default=None,
                    help="Retard fixe (jours) ; remplace le scénario")
    ap.add_argument("--demand-multiplier", type=float, default=1.0)
    ap.add_argument("--n-runs", type=int, default=200)
    ap.add_argument("--service-target", type=float, default=None)
    ap.add_argument("--run-upstream", action="store_true",
                    help="Relancer l'Agent 1 depuis ses fichiers intermédiaires")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    out = run_pipeline(args.scenario, args.delay_days, args.demand_multiplier,
                       args.n_runs, args.service_target, args.run_upstream)

    PIPELINE_DIR.mkdir(parents=True, exist_ok=True)
    (PIPELINE_DIR / "rapport_final.md").write_text(out["report"], encoding="utf-8")
    summary = {"log": out["log"],
               "agent3_metrics": out["agent3"]["metrics"],
               "agent4_summary": (out.get("agent4") or {}).get("summary")}
    (PIPELINE_DIR / "pipeline_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(out["log"]))
    print(f"\nRapport : {PIPELINE_DIR / 'rapport_final.md'}")


if __name__ == "__main__":
    main()

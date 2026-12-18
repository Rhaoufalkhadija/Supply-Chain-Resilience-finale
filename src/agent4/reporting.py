"""Contrat JSON et rapport lisible de l'Agent 4."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.agent4 import config as cfg

LIMITATIONS = [
    "Les coûts (possession, rupture, primes de transport) sont des hypothèses "
    "paramétriques en proportion du prix M5 ; ils doivent être remplacés par "
    "les coûts réels de l'entreprise avant toute décision.",
    "L'efficacité des stratégies (fournisseur alternatif, itinéraire, fret "
    "express) est modélisée par des leviers simples (délai, réduction du retard) ; "
    "aucune donnée réelle sur ces alternatives n'est disponible dans le projet.",
    "Les recommandations héritent des limites de l'Agent 3 : stocks initiaux, "
    "délais nominaux et lien AIS -> retard sont des hypothèses.",
    "Seules les séries de niveau de risque >= Modéré sont optimisées ; les autres "
    "restent sans action.",
    "L'optimisation est faite série par série (pas de contrainte de capacité "
    "d'entrepôt ni de budget global).",
]


def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if np.isnan(obj) else round(float(obj), 6)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def build_summary(recs, comparison, best, n_total, evals_base):
    n = len(recs)
    acted = recs[recs["recommended_option"] != "S0"]
    fam = acted["recommended_family"].value_counts().to_dict()
    return {
        "n_series_total": int(n_total),
        "n_series_analysed": int(n),
        "n_series_with_action": int(len(acted)),
        "n_series_no_action": int(n - len(acted)),
        "recommended_families": {k: int(v) for k, v in fam.items()},
        "n_target_met_before": int((recs["fill_rate_before"] >= cfg.SERVICE_TARGET).sum()),
        "n_target_met_after": int((recs["fill_rate_after"] >= cfg.SERVICE_TARGET).sum()),
        "expected_lost_units_before": float(recs["lost_units_before"].sum()),
        "expected_lost_units_after": float(recs["lost_units_after"].sum()),
        "expected_lost_units_avoided": float(recs["lost_units_before"].sum()
                                             - recs["lost_units_after"].sum()),
        "total_cost_before": float(recs["cost_before"].sum()),
        "total_cost_after": float(recs["cost_after"].sum()),
        "net_gain": float(recs["gain"].sum()),
        "net_cost_change": float(recs["cost_after"].sum() - recs["cost_before"].sum()),
        "strategy_spend": float(recs["strategy_cost"].sum()),
        "best_global_option": {
            "option_id": best["option_id"], "label": best["option_label"],
            "family": best["family_label"], "fill_rate": float(best["fill_rate"]),
            "cost_total": float(best["cost_total"]),
        },
    }


def build_report(payload):
    """Rapport de recommandations en Markdown (français)."""
    s = payload["summary"]
    src = payload["source"]
    sc = src["scenario"]
    lines = []
    a = lines.append
    a("# Rapport de recommandations — Agent 4 (Optimiseur-Contingence)\n")
    a(f"**Scénario :** {sc.get('scenario') or sc.get('name')}  ")
    a(f"**Cible de service :** {src['service_target']:.0%} par produit  ")
    a(f"**Réplications Monte-Carlo :** {src['n_runs']}\n")
    a("## 1. Constat\n")
    a(f"{s['n_series_analysed']} séries sur {s['n_series_total']} présentent un risque "
      f"≥ {src['at_risk_min_level']} et ont été optimisées. Sans action, la perte "
      f"attendue est de **{s['expected_lost_units_before']:.0f} unités** et seules "
      f"{s['n_target_met_before']} séries respectent la cible de service.\n")
    a("## 2. Recommandation\n")
    a(f"Avec les actions recommandées série par série, la perte attendue tombe à "
      f"**{s['expected_lost_units_after']:.0f} unités** "
      f"({s['expected_lost_units_avoided']:.0f} évitées) et "
      f"{s['n_target_met_after']} séries respectent la cible.")
    if s["net_gain"] >= 0:
        a(f"Le coût total attendu passe de {s['total_cost_before']:.0f} à "
          f"{s['total_cost_after']:.0f} u.m. : **gain net de {s['net_gain']:.0f} u.m.** "
          f"(surcoûts d'actions inclus : {s['strategy_spend']:.0f} u.m.).\n")
    else:
        a(f"Le coût total attendu passe de {s['total_cost_before']:.0f} à "
          f"{s['total_cost_after']:.0f} u.m. : **surcoût net de {-s['net_gain']:.0f} u.m.**, "
          f"qui correspond au prix de la garantie de service ({s['strategy_spend']:.0f} u.m. "
          f"d'actions, en partie compensées par les ruptures évitées).\n")
    if s["recommended_families"]:
        a("Répartition des actions recommandées :\n")
        for fam, n in sorted(s["recommended_families"].items(), key=lambda x: -x[1]):
            label = next((o["family_label"] for o in cfg.OPTIONS if o["family"] == fam), fam)
            a(f"- {label} : {n} séries")
        a("")
    b = s["best_global_option"]
    a(f"Si une seule stratégie devait être appliquée à tous les produits à risque (cible "
      f"de service agrégée), la meilleure serait **{b['label']}** (taux de service {b['fill_rate']:.1%}, "
      f"coût {b['cost_total']:.0f} u.m.).\n")
    a("## 3. Comparaison des stratégies (application uniforme)\n")
    a("| Stratégie | Taux de service | Unités perdues | Coût total (u.m.) | Séries à la cible |")
    a("|---|---|---|---|---|")
    for r in payload["strategy_comparison"]:
        a(f"| {r['option_label']} | {r['fill_rate']:.1%} | {r['lost_units_mean']:.0f} | "
          f"{r['cost_total']:.0f} | {int(r['n_meeting_target'])}/{int(r['n_series'])} |")
    a("\n## 4. Produits prioritaires (plus fort gain)\n")
    a("| Série | Action recommandée | Service avant → après | Gain (u.m.) |")
    a("|---|---|---|---|")
    top = sorted(payload["recommendations"], key=lambda r: -r["gain"])[:10]
    for r in top:
        a(f"| {r['series_id']} | {r['recommended_label']} | "
          f"{r['fill_rate_before']:.1%} → {r['fill_rate_after']:.1%} | {r['gain']:.1f} |")
    a("\n## 5. Limites\n")
    for lim in payload["limitations"]:
        a(f"- {lim}")
    return "\n".join(lines) + "\n"


def write_outputs(payload, report, json_path=None, report_path=None):
    json_path = Path(json_path or cfg.AGENT4_RECOMMENDATIONS_FILE)
    report_path = Path(report_path or cfg.REPORT_FILE)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    report_path.write_text(report, encoding="utf-8")
    return json_path, report_path


def now_utc():
    return datetime.now(timezone.utc).isoformat()

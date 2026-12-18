"""Sélection des meilleures actions par série et au niveau global."""

import numpy as np
import pandas as pd

from src.agent4 import config as cfg

NO_ACTION = "S0"


def select_recommendations(evals, target=None, min_gain=None):
    """Pour chaque série : coût minimal sous contrainte de taux de service.

    1. Options admissibles : taux de service >= cible.
    2. Parmi elles, coût total espéré minimal.
    3. Si aucune n'est admissible : meilleur taux de service (puis coût).
    4. On ne quitte « aucune action » que si le gain dépasse ``min_gain``
       (en proportion du coût de référence) ou si la cible n'est atteinte
       qu'avec une action.
    """
    target = cfg.SERVICE_TARGET if target is None else target
    min_gain = cfg.MIN_RELATIVE_GAIN if min_gain is None else min_gain
    rows = []
    for sid, g in evals.groupby("series_id", sort=False):
        base = g[g["option_id"] == NO_ACTION].iloc[0]
        feasible = g[g["fill_rate"] >= target]
        if len(feasible):
            best = feasible.sort_values(["cost_total", "fill_rate"], ascending=[True, False]).iloc[0]
            target_met = True
        else:
            best = g.sort_values(["fill_rate", "cost_total"], ascending=[False, True]).iloc[0]
            target_met = False

        base_ok = base["fill_rate"] >= target
        gain = base["cost_total"] - best["cost_total"]
        if (best["option_id"] != NO_ACTION and base_ok
                and gain < min_gain * base["cost_total"]):
            best, target_met, gain = base, True, 0.0
            reason = "Gain marginal : le risque est déjà acceptable sans action."
        elif best["option_id"] == NO_ACTION:
            reason = ("Cible de service déjà atteinte sans action." if base_ok
                      else "Aucune option n'améliore le service de façon utile.")
        elif target_met:
            reason = ("Option la moins coûteuse atteignant le taux de service cible "
                      f"({target:.0%}).")
        else:
            reason = ("Cible non atteignable avec le catalogue ; option offrant "
                      "le meilleur taux de service.")

        rows.append({
            "series_id": sid,
            "recommended_option": best["option_id"],
            "recommended_family": best["family"],
            "recommended_label": best["option_label"],
            "target_met": bool(target_met),
            "fill_rate_before": base["fill_rate"],
            "fill_rate_after": best["fill_rate"],
            "p_stockout_before": base["p_stockout"],
            "p_stockout_after": best["p_stockout"],
            "lost_units_before": base["lost_units_mean"],
            "lost_units_after": best["lost_units_mean"],
            "cost_before": base["cost_total"],
            "cost_after": best["cost_total"],
            "strategy_cost": best["cost_strategy"],
            "gain": base["cost_total"] - best["cost_total"],
            "reason": reason,
        })
    return pd.DataFrame(rows)


def compare_uniform(evals, target=None):
    """Applique chaque option à toutes les séries analysées (vue globale)."""
    target = cfg.SERVICE_TARGET if target is None else target
    g = evals.groupby(["option_id", "family", "family_label", "option_label"], sort=False)
    out = g.apply(lambda d: pd.Series({
        "fill_rate": 1.0 - d["lost_matrix_total"].sum() / max(d["demand_matrix_total"].sum(), 1e-9),
        "lost_units_mean": d["lost_units_mean"].sum(),
        "mean_p_stockout": d["p_stockout"].mean(),
        "cost_holding": d["cost_holding"].sum(),
        "cost_stockout": d["cost_stockout"].sum(),
        "cost_strategy": d["cost_strategy"].sum(),
        "cost_total": d["cost_total"].sum(),
        "n_meeting_target": int((d["fill_rate"] >= target).sum()),
        "n_series": int(len(d)),
    }), include_groups=False).reset_index()
    return out


def best_global(comparison, target=None):
    """Option uniforme minimisant le coût (sous cible de service agrégée)."""
    target = cfg.SERVICE_TARGET if target is None else target
    ok = comparison[comparison["fill_rate"] >= target]
    if len(ok):
        return ok.sort_values("cost_total").iloc[0]
    return comparison.sort_values(["fill_rate", "cost_total"], ascending=[False, True]).iloc[0]

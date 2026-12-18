"""Calcul des indicateurs de risque de rupture de l'Agent 3."""

import numpy as np
import pandas as pd

from src.agent3 import config as cfg


def classify_risk(p_stockout):
    """Convertit une probabilité de rupture en niveau de risque."""
    for upper, level in cfg.RISK_THRESHOLDS:
        if p_stockout < upper:
            return level
    return cfg.RISK_THRESHOLDS[-1][1]


def day_to_date(day, dates):
    """Convertit un jour de simulation (1..T) en date ISO (None si absent)."""
    if day is None or (isinstance(day, float) and np.isnan(day)):
        return None
    idx = int(np.clip(round(day), 1, len(dates))) - 1
    return pd.Timestamp(dates[idx]).strftime("%Y-%m-%d")


def build_signal_table(summary, baseline, table, dates):
    """Fusionne résultats du scénario, du scénario nominal et méta-données."""
    base = baseline[["series_id", "p_stockout", "fill_rate", "lost_units_mean"]].rename(
        columns={"p_stockout": "p_stockout_baseline",
                 "fill_rate": "fill_rate_baseline",
                 "lost_units_mean": "lost_units_baseline"})
    meta = table[["series_id", "item_id", "dept_id", "cat_id", "store_id",
                  "state_id", "mu_bar", "sell_price", "unit_cost"]]
    df = summary.merge(base, on="series_id").merge(meta, on="series_id")
    df["risk_level"] = df["p_stockout"].map(classify_risk)
    df["risk_uplift"] = df["p_stockout"] - df["p_stockout_baseline"]
    df["revenue_at_risk"] = df["lost_units_mean"] * df["sell_price"]
    for q in ("p10", "p50", "p90"):
        df[f"stockout_date_{q}"] = df[f"first_stockout_day_{q}"].map(
            lambda d: day_to_date(d, dates))
    order = {lvl: i for i, lvl in enumerate(cfg.RISK_ORDER)}
    df["risk_rank"] = df["risk_level"].map(order)
    return df.sort_values(["risk_rank", "p_stockout"], ascending=[False, False]
                          ).reset_index(drop=True)


def portfolio_metrics(df, result):
    """Indicateurs globaux (tous produits confondus)."""
    total_demand = result.demand.sum(axis=0)           # (n_runs,)
    total_lost = result.lost.sum(axis=0)
    fill_runs = 1.0 - total_lost / np.maximum(total_demand, 1e-9)
    dist = df["risk_level"].value_counts().reindex(cfg.RISK_ORDER, fill_value=0)
    return {
        "n_series": int(len(df)),
        "risk_distribution": {k: int(v) for k, v in dist.items()},
        "n_series_high_or_critical": int((df["risk_rank"] >= 2).sum()),
        "mean_p_stockout": float(df["p_stockout"].mean()),
        "mean_p_stockout_baseline": float(df["p_stockout_baseline"].mean()),
        "portfolio_fill_rate": float(fill_runs.mean()),
        "portfolio_fill_rate_p10": float(np.quantile(fill_runs, 0.10)),
        "expected_lost_units": float(df["lost_units_mean"].sum()),
        "expected_lost_units_baseline": float(df["lost_units_baseline"].sum()),
        "expected_revenue_at_risk": float(df["revenue_at_risk"].sum()),
        "mean_simulated_delay_days": float(result.delays.mean()),
        "p90_simulated_delay_days": float(np.quantile(result.delays, 0.9)),
    }


def category_summary(df):
    g = df.groupby("cat_id").agg(
        n_series=("series_id", "count"),
        mean_p_stockout=("p_stockout", "mean"),
        mean_fill_rate=("fill_rate", "mean"),
        expected_lost_units=("lost_units_mean", "sum"),
        revenue_at_risk=("revenue_at_risk", "sum"),
        n_high_or_critical=("risk_rank", lambda s: int((s >= 2).sum())),
    ).reset_index()
    return g

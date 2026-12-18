"""Modèle de coûts de l'Agent 4 (valeurs espérées sur l'horizon)."""

from src.agent4 import config as cfg


def compute_costs(summary, table, option):
    """Ajoute les colonnes de coûts à un résumé Monte-Carlo (une ligne par série).

    coût total = possession + ruptures + surcoût de la stratégie
    - possession : stock moyen x taux journalier x coût d'achat
    - ruptures   : unités perdues x marge x (1 + goodwill)
    - stratégie  : primes sur les unités concernées + coût fixe
    """
    df = summary.merge(table[["series_id", "sell_price", "unit_cost"]], on="series_id")
    h_day = cfg.HOLDING_RATE_ANNUAL / 365.0
    margin = df["sell_price"] - df["unit_cost"]

    df["cost_holding"] = df["hold_unit_days_mean"] * h_day * df["unit_cost"]
    df["cost_stockout"] = df["lost_units_mean"] * margin * (1.0 + cfg.STOCKOUT_GOODWILL)
    df["cost_strategy"] = df["unit_cost"] * (
        option["premium_pipeline"] * df["pipeline_units"]
        + option["premium_window"] * df["window_units_mean"]
        + option["premium_emergency"] * df["emergency_units"]
    ) + (option["fixed_cost"] if option["id"] != "S0" else 0.0)
    df["cost_total"] = df["cost_holding"] + df["cost_stockout"] + df["cost_strategy"]
    return df

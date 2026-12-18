"""Évaluation Monte-Carlo de chaque option de contingence.

Réutilise le simulateur SimPy de l'Agent 3 avec les mêmes graines et les
mêmes retards (nombres aléatoires communs) : les écarts entre options
viennent uniquement de la stratégie, pas du hasard.
"""

import pandas as pd

from src.agent3.simulator import Intervention, run_monte_carlo
from src.agent4 import config as cfg
from src.agent4.costs import compute_costs


def evaluate_options(specs, series_index, delays, table, seed, demand_multiplier=1.0,
                     options=None):
    """Retourne un DataFrame long : une ligne par (série, option)."""
    options = options or cfg.OPTIONS
    table_idx = table.set_index("series_id", drop=False)
    sub_table = table_idx.loc[[s.series_id for s in specs]].reset_index(drop=True)
    frames = []
    for opt in options:
        iv = Intervention(**opt["iv"])
        ivs = {s.series_id: iv for s in specs} if opt["iv"] else {}
        res = run_monte_carlo(specs, delays, seed=seed, interventions=ivs,
                              demand_multiplier=demand_multiplier,
                              series_index=series_index)
        df = compute_costs(res.summary, sub_table, opt)
        df["option_id"] = opt["id"]
        df["family"] = opt["family"]
        df["family_label"] = opt["family_label"]
        df["option_label"] = opt["label"]
        frames.append(df.assign(
            lost_matrix_total=res.lost.sum(axis=1),
            demand_matrix_total=res.demand.sum(axis=1)))
    return pd.concat(frames, ignore_index=True)

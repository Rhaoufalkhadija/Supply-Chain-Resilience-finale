"""Chargement et préparation des entrées de l'Agent 3.

L'Agent 3 consomme les contrats produits par les agents 1 et 2 :
- ``outputs/agent1/agent1_signals.json``  (signaux maritimes AIS) ;
- ``outputs/agent2/forecasts/agent2_demand_forecasts.json`` (prévisions
  de demande à 28 jours par série produit x magasin).
"""

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.agent3 import config as cfg

logger = logging.getLogger(__name__)

SERIES_COLUMNS = [
    "series_id", "item_id", "dept_id", "cat_id", "store_id", "state_id",
]


# ---------------------------------------------------------------------
# Agent 1
# ---------------------------------------------------------------------
def load_agent1_signals(path=None):
    """Charge et valide le contrat JSON de l'Agent 1."""
    path = Path(path or cfg.AGENT1_SIGNALS_FILE)
    if not path.exists():
        raise FileNotFoundError(f"Signaux Agent 1 introuvables : {path}")

    with open(path, encoding="utf-8") as f:
        payload = json.load(f)

    required = ["schema_version", "agent_id", "waiting_signals",
                "congestion_signals", "risk_indicators", "metrics"]
    missing = [k for k in required if k not in payload]
    if missing:
        raise ValueError(f"Contrat Agent 1 invalide, clés absentes : {missing}")
    if not payload["waiting_signals"]:
        raise ValueError("Aucun signal d'attente dans le contrat Agent 1.")
    return payload


# ---------------------------------------------------------------------
# Agent 2
# ---------------------------------------------------------------------
def load_agent2_forecasts(json_path=None, csv_path=None):
    """Retourne (prévisions par série, métadonnées).

    Colonnes : series_id, item_id, dept_id, cat_id, store_id, state_id,
    date, predicted_sales. La source principale est le JSON de l'Agent 2 ;
    le CSV sert de repli.
    """
    json_path = Path(json_path or cfg.AGENT2_FORECASTS_JSON)
    csv_path = Path(csv_path or cfg.AGENT2_FORECASTS_CSV)

    if json_path.exists():
        with open(json_path, encoding="utf-8") as f:
            data = json.load(f)
        df = pd.DataFrame(data["series_forecasts"]).rename(columns={
            "department": "dept_id", "category": "cat_id",
            "store": "store_id", "state": "state_id",
        })
        meta = {"metadata": data.get("metadata", {}),
                "summary": data.get("summary", {}),
                "daily_forecasts": data.get("daily_forecasts", [])}
        source = json_path
    elif csv_path.exists():
        df = pd.read_csv(csv_path).rename(columns={"id": "series_id"})
        df = df.rename(columns={"d": "day"})
        meta = {"metadata": {}, "summary": {}, "daily_forecasts": []}
        source = csv_path
    else:
        raise FileNotFoundError("Aucune prévision de l'Agent 2 trouvée.")

    df["date"] = pd.to_datetime(df["date"])
    df["predicted_sales"] = df["predicted_sales"].astype(float)
    keep = SERIES_COLUMNS + ["date", "predicted_sales"]
    df = df[keep].sort_values(["series_id", "date"]).reset_index(drop=True)
    meta["source_file"] = str(source)
    return df, meta


def reconcile_forecasts(forecasts, meta, tolerance=0.05):
    """Vérifie que la somme des prévisions par série égale les totaux
    journaliers publiés par l'Agent 2. Retourne le plus grand écart."""
    daily = meta.get("daily_forecasts") or []
    if not daily:
        return None
    ref = pd.DataFrame(daily)
    ref["date"] = pd.to_datetime(ref["date"])
    calc = forecasts.groupby("date")["predicted_sales"].sum()
    merged = ref.set_index("date")["total_predicted_sales"].to_frame().join(
        calc.rename("calc"))
    max_gap = float((merged["total_predicted_sales"] - merged["calc"]).abs().max())
    if max_gap > tolerance:
        raise ValueError(f"Incohérence Agent 2 : écart max {max_gap:.3f}")
    return max_gap


# ---------------------------------------------------------------------
# Prix unitaires
# ---------------------------------------------------------------------
def build_series_prices(forecast_series, sell_prices_file=None,
                        reference_week=None, chunksize=2_000_000):
    """Dérive le dernier prix connu de chaque série depuis sell_prices.csv."""
    sell_prices_file = Path(sell_prices_file or cfg.M5_SELL_PRICES_FILE)
    reference_week = reference_week or cfg.PRICE_REFERENCE_WEEK
    keys = set(zip(forecast_series["store_id"], forecast_series["item_id"]))

    parts = []
    for chunk in pd.read_csv(sell_prices_file, chunksize=chunksize):
        chunk = chunk[chunk["wm_yr_wk"] <= reference_week]
        mask = [(s, i) in keys for s, i in zip(chunk["store_id"], chunk["item_id"])]
        parts.append(chunk[mask])
    prices = (pd.concat(parts).sort_values("wm_yr_wk")
              .groupby(["store_id", "item_id"]).tail(1))
    return prices[["store_id", "item_id", "wm_yr_wk", "sell_price"]]


def load_series_prices(series_meta, prices_file=None):
    """Retourne un DataFrame series_id -> sell_price.

    Ordre de priorité : fichier dérivé, reconstruction depuis M5, puis
    repli sur la médiane des prix connus (signalé par un avertissement).
    """
    prices_file = Path(prices_file or cfg.SERIES_PRICES_FILE)
    if prices_file.exists():
        prices = pd.read_csv(prices_file)
        out = prices.rename(columns={"id": "series_id"})[["series_id", "sell_price"]]
    elif cfg.M5_SELL_PRICES_FILE.exists():
        built = build_series_prices(series_meta)
        out = series_meta.merge(built, on=["store_id", "item_id"], how="left")[
            ["series_id", "sell_price"]]
        prices_file.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(prices_file, index=False)
    else:
        logger.warning("Prix indisponibles : prix unitaire fixé à 4.0 par défaut.")
        out = series_meta[["series_id"]].assign(sell_price=4.0)

    out = series_meta[["series_id"]].merge(out, on="series_id", how="left")
    out["sell_price"] = out["sell_price"].fillna(out["sell_price"].median())
    return out


# ---------------------------------------------------------------------
# Table de séries pour la simulation
# ---------------------------------------------------------------------
def build_series_table(forecasts, prices):
    """Une ligne par série : prévision journalière (liste), moyenne, prix."""
    meta = forecasts[SERIES_COLUMNS].drop_duplicates("series_id")
    mu = (forecasts.pivot(index="series_id", columns="date",
                          values="predicted_sales").sort_index(axis=1))
    dates = list(mu.columns)
    table = meta.set_index("series_id").loc[mu.index].reset_index()
    table["mu"] = [row for row in mu.to_numpy()]
    table["mu_bar"] = mu.mean(axis=1).to_numpy()
    table = table.merge(prices, on="series_id", how="left")
    table["unit_cost"] = table["sell_price"] * cfg.UNIT_COST_RATIO
    return table, dates

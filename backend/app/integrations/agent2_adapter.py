"""Adaptateur d'intégration pour l'Agent 2 (Prévisionniste-Demande)."""

import csv
import json
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.config import Config
from backend.app.database.db import log_agent_event
from src.agent2 import config as cfg2
from src.agent2.agent import DemandForecastingAgent

_LOCK = threading.Lock()
_CACHE: Dict[str, Any] = {"mtime": None, "payload": None, "series_index": None, "prices": None}

# Métriques réelles observées dans notebooks/agent2_02_modelisation_prevision_demande.ipynb (cellule 36)
NOTEBOOK_VALIDATION_METRICS = [
    {
        "model": "Random Forest",
        "selected": True,
        "mae": 0.9602,
        "rmse": 1.7785,
        "wape_percent": 74.22,
        "rmsse": None,
        "bias": None,
        "validation_duration_s": 274.80,
    },
    {
        "model": "HistGradientBoosting",
        "selected": False,
        "mae": 0.9801,
        "rmse": 1.8125,
        "wape_percent": 75.76,
        "rmsse": None,
        "bias": None,
        "validation_duration_s": 30.88,
    },
    {
        "model": "Ridge",
        "selected": False,
        "mae": 1.0469,
        "rmse": 1.8403,
        "wape_percent": 80.93,
        "rmsse": None,
        "bias": None,
        "validation_duration_s": 15.00,
    },
    {
        "model": "Seasonal Naive",
        "selected": False,
        "mae": 1.12,
        "rmse": 2.34,
        "wape_percent": 86.67,
        "rmsse": None,
        "bias": None,
        "validation_duration_s": None,
    },
]


def _load_prices_map() -> Dict[str, float]:
    if _CACHE["prices"] is not None:
        return _CACHE["prices"]
    prices: Dict[str, float] = {}
    p_file = Config.OUTPUTS_DIR / "agent3" / "series_prices.csv"
    if p_file.exists():
        with p_file.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                sid = row.get("id") or row.get("series_id")
                val = row.get("sell_price")
                if sid and val:
                    try:
                        prices[sid] = float(val)
                    except ValueError:
                        pass
    _CACHE["prices"] = prices
    return prices


def _build_series_index(payload: Dict[str, Any]) -> Dict[str, Any]:
    prices = _load_prices_map()
    by_series: Dict[str, Dict[str, Any]] = {}
    daily_by_cat: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for row in payload.get("series_forecasts", []):
        sid = row["series_id"]
        entry = by_series.get(sid)
        if entry is None:
            entry = {
                "series_id": sid,
                "item_id": row["item_id"],
                "department": row["department"],
                "category": row["category"],
                "store": row["store"],
                "state": row["state"],
                "sell_price": prices.get(sid),
                "points": [],
            }
            by_series[sid] = entry
        pred = float(row["predicted_sales"])
        entry["points"].append({"day": row["day"], "date": row["date"], "predicted_sales": pred})
        daily_by_cat[row["category"]][row["date"]] += pred

    products = []
    for sid, entry in by_series.items():
        entry["points"].sort(key=lambda x: x["date"])
        vals = [p["predicted_sales"] for p in entry["points"]]
        total = sum(vals)
        n = max(len(vals), 1)
        entry["total_predicted_sales"] = round(total, 4)
        entry["average_daily_sales"] = round(total / n, 4)
        entry["min_daily_sales"] = round(min(vals), 4)
        entry["max_daily_sales"] = round(max(vals), 4)
        products.append(
            {
                "series_id": sid,
                "item_id": entry["item_id"],
                "department": entry["department"],
                "category": entry["category"],
                "store": entry["store"],
                "state": entry["state"],
                "sell_price": entry["sell_price"],
                "total_predicted_sales": entry["total_predicted_sales"],
                "average_daily_sales": entry["average_daily_sales"],
                "min_daily_sales": entry["min_daily_sales"],
                "max_daily_sales": entry["max_daily_sales"],
            }
        )

    products.sort(key=lambda x: x["total_predicted_sales"], reverse=True)
    categories = sorted({p["category"] for p in products})
    stores = sorted({p["store"] for p in products})
    states = sorted({p["state"] for p in products})

    daily_category_series = []
    dates = [d["date"] for d in payload.get("daily_forecasts", [])]
    for dt in dates:
        row_d = {"date": dt}
        for cat in categories:
            row_d[cat] = round(daily_by_cat[cat].get(dt, 0.0), 2)
        daily_category_series.append(row_d)

    return {
        "by_series": by_series,
        "products": products,
        "categories": categories,
        "stores": stores,
        "states": states,
        "daily_by_category": daily_category_series,
    }


def load_agent2_payload() -> Dict[str, Any]:
    path = Config.OUTPUTS_DIR / "agent2" / "forecasts" / "agent2_demand_forecasts.json"
    if not path.exists():
        raise FileNotFoundError(f"Fichier de prévisions Agent 2 introuvable : {path}")

    mtime = path.stat().st_mtime
    with _LOCK:
        if _CACHE["payload"] is not None and _CACHE["mtime"] == mtime:
            return _CACHE["payload"]
        with path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        _CACHE["payload"] = payload
        _CACHE["mtime"] = mtime
        _CACHE["series_index"] = _build_series_index(payload)
        return payload


def _get_index() -> Dict[str, Any]:
    load_agent2_payload()
    return _CACHE["series_index"]


def get_forecast_overview() -> Dict[str, Any]:
    payload = load_agent2_payload()
    idx = _get_index()
    model_exists = cfg2.MODEL_PATH.exists()
    raw_sales_exists = cfg2.SALES_FILE.exists()
    return {
        "metadata": payload.get("metadata", {}),
        "summary": payload.get("summary", {}),
        "daily_forecasts": payload.get("daily_forecasts", []),
        "category_forecasts": payload.get("category_forecasts", []),
        "daily_by_category": idx["daily_by_category"],
        "filters": {
            "categories": idx["categories"],
            "stores": idx["stores"],
            "states": idx["states"],
        },
        "model_metrics": {
            "source": "notebooks/agent2_02_modelisation_prevision_demande.ipynb (validation récursive 28 jours)",
            "selected_model": "Random Forest",
            "available_metrics": ["MAE", "RMSE", "WAPE"],
            "unavailable_metrics": ["RMSSE", "Bias"],
            "models": NOTEBOOK_VALIDATION_METRICS,
        },
        "runtime_status": {
            "forecasts_available": True,
            "model_file_available": model_exists,
            "expected_model_path": str(cfg2.MODEL_PATH.relative_to(Config.PROJECT_ROOT)),
            "historical_sales_available": raw_sales_exists,
            "note": (
                "Les prévisions existantes sont chargées sans nécessiter random_forest_final.joblib."
                if not model_exists
                else "Modèle entraîné disponible."
            ),
        },
    }


def list_forecast_products(
    category: Optional[str] = None,
    store: Optional[str] = None,
    state: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    idx = _get_index()
    q = (search or "").strip().lower()
    items = []
    for p in idx["products"]:
        if category and category != "ALL" and p["category"] != category:
            continue
        if store and store != "ALL" and p["store"] != store:
            continue
        if state and state != "ALL" and p["state"] != state:
            continue
        if q and q not in p["series_id"].lower() and q not in p["item_id"].lower():
            continue
        items.append(p)

    total = len(items)
    start = max(page - 1, 0) * page_size
    end = start + page_size
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items[start:end],
    }


def get_product_forecast(series_id: str, horizon: int = 28) -> Dict[str, Any]:
    payload = load_agent2_payload()
    idx = _get_index()
    entry = idx["by_series"].get(series_id)
    if entry is None:
        raise KeyError(f"Série introuvable dans les prévisions Agent 2 : {series_id}")

    horizon = max(1, min(int(horizon), len(entry["points"])))
    pts = entry["points"][:horizon]
    cat_avg = next(
        (c["average_predicted_sales"] for c in payload.get("category_forecasts", []) if c["category"] == entry["category"]),
        None,
    )
    return {
        "series_id": entry["series_id"],
        "item_id": entry["item_id"],
        "department": entry["department"],
        "category": entry["category"],
        "store": entry["store"],
        "state": entry["state"],
        "sell_price": entry["sell_price"],
        "horizon_days": horizon,
        "total_predicted_sales": round(sum(p["predicted_sales"] for p in pts), 4),
        "average_daily_sales": round(sum(p["predicted_sales"] for p in pts) / horizon, 4),
        "category_average_daily_sales": cat_avg,
        "historical_actuals_available": cfg2.SALES_FILE.exists(),
        "historical_actuals_note": (
            "Historique brut des ventes M5 non disponible (data/m5/sales_train_evaluation.csv absent). "
            "Seules les prévisions validées à 28 jours sont affichées."
            if not cfg2.SALES_FILE.exists()
            else None
        ),
        "forecasts": pts,
    }


def execute_agent2_check() -> Dict[str, Any]:
    """Exécute DemandForecastingAgent.run() si le modèle .joblib est présent, sinon signale clairement le manque."""
    t0 = time.perf_counter()
    if not cfg2.MODEL_PATH.exists():
        rel = str(cfg2.MODEL_PATH.relative_to(Config.PROJECT_ROOT))
        msg = (
            f"Modèle entraîné absent : {rel}. "
            "Les prévisions existantes (agent2_demand_forecasts.json) restent pleinement consultables."
        )
        log_agent_event(
            "agent2",
            "model_run",
            "warning",
            msg,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            details={"missing_file": rel},
        )
        raise FileNotFoundError(msg)

    agent = DemandForecastingAgent()
    signals = agent.run()
    dur = int((time.perf_counter() - t0) * 1000)
    log_agent_event("agent2", "model_run", "success", "Agent 2 exécuté avec succès.", duration_ms=dur)
    return {"status": "completed", "duration_ms": dur, "summary": signals.get("summary")}


def get_agent2_status() -> Dict[str, Any]:
    forecast_exists = cfg2.FORECAST_JSON_PATH.exists()
    model_exists = cfg2.MODEL_PATH.exists()
    sales_exists = cfg2.SALES_FILE.exists()
    missing = []
    if not model_exists:
        missing.append("outputs/agent2/models/random_forest_final.joblib")
    if not sales_exists:
        missing.append("data/m5/sales_train_evaluation.csv")
    if forecast_exists:
        payload = load_agent2_payload()
        md = payload.get("metadata", {})
        return {
            "agent_id": "agent2",
            "name": "Demand Forecaster",
            "french_name": "Agent 2 — Prévisionniste-Demande",
            "status": "ready",
            "output_available": True,
            "model_available": model_exists,
            "last_run": md.get("generated_at"),
            "metrics": {
                "model": md.get("model"),
                "series_count": md.get("series_count"),
                "forecast_count": md.get("forecast_count"),
                "horizon_days": md.get("forecast_horizon_days"),
                "total_predicted_sales": payload.get("summary", {}).get("total_predicted_sales"),
            },
            "missing_files": missing,
        }
    return {
        "agent_id": "agent2",
        "name": "Demand Forecaster",
        "french_name": "Agent 2 — Prévisionniste-Demande",
        "status": "missing_output",
        "output_available": False,
        "model_available": model_exists,
        "last_run": None,
        "metrics": None,
        "missing_files": ["outputs/agent2/forecasts/agent2_demand_forecasts.json"] + missing,
    }

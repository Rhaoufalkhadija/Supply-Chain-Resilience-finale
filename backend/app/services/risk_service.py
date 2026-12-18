"""Service centralisé de gestion des risques (Page 5)."""

from typing import Any, Dict, List, Optional

from backend.app.integrations.agent1_adapter import load_agent1_payload
from backend.app.integrations.agent3_adapter import load_agent3_baseline_payload
from src.agent3 import config as cfg3


def _impact_band(revenue_at_risk: float) -> str:
    if revenue_at_risk >= 10.0:
        return "Majeur (>=10 $)"
    if revenue_at_risk >= 3.0:
        return "Significatif (3-10 $)"
    if revenue_at_risk >= 1.0:
        return "Modéré (1-3 $)"
    return "Mineur (<1 $)"


def _threshold_bounds():
    """Bornes (min, max, niveau) des niveaux de risque, lues dans la configuration de l'Agent 3."""
    bounds, lower = [], 0.0
    for upper, level in cfg3.RISK_THRESHOLDS:
        bounds.append((lower, min(upper, 1.0), level))
        lower = upper
    return bounds


def _band_label(lo: float, hi: float, level: str) -> str:
    if lo <= 0:
        return f"{level} (<{hi:.0%})"
    if hi >= 1.0:
        return f"{level} (>={lo:.0%})"
    return f"{level} ({lo:.0%}-{hi:.0%})"


def _prob_band(p_stockout: float) -> str:
    for lo, hi, level in _threshold_bounds():
        if p_stockout < hi or hi >= 1.0:
            return _band_label(lo, hi, level)
    return _band_label(*_threshold_bounds()[-1])


def get_risks_overview(
    severity: Optional[str] = None,
    category: Optional[str] = None,
    agent_source: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    a1 = load_agent1_payload()
    a3 = load_agent3_baseline_payload()

    risk_items: List[Dict[str, Any]] = []

    # 1. Risques produits issus de l'Agent 3 (600 séries réelles)
    for sig in a3.get("stockout_signals", []):
        risk_items.append(
            {
                "risk_id": sig["signal_id"],
                "title": f"Rupture potentielle — {sig['item_id']} ({sig['store_id']})",
                "category": "Rupture de stock",
                "product_category": sig["cat_id"],
                "series_id": sig["series_id"],
                "severity": sig["risk_level"],
                "probability": sig["p_stockout"],
                "impact_value": sig["revenue_at_risk"],
                "impact_unit": "$ (revenu à risque)",
                "lost_units_mean": sig["lost_units_mean"],
                "fill_rate": sig["fill_rate"],
                "event_date": sig.get("stockout_date_p50"),
                "agent": "Agent 3 — Simulateur-Rupture",
                "agent_id": "agent3",
            }
        )

    # 2. Risques externes majeurs issus de l'Agent 1 (attentes longues at_anchor uniquement,
    # sans inventer de probabilité artificielle là où l'Agent 1 indique que ce sont des observations AIS)
    long_anchor_waits = [
        w for w in a1.get("waiting_signals", [])
        if w.get("waiting_category") == "at_anchor" and float(w.get("estimated_duration") or 0.0) >= 720.0
    ]
    long_anchor_waits.sort(key=lambda x: float(x.get("estimated_duration") or 0.0), reverse=True)
    for w in long_anchor_waits[:100]:
        hrs = round(float(w.get("estimated_duration") or 0.0) / 60.0, 2)
        sev = "Critique" if hrs >= 48.0 else "Élevé"
        risk_items.append(
            {
                "risk_id": f"AIS_WAIT_{w.get('signal_id')}",
                "title": f"Attente prolongée au mouillage — {w.get('vessel_name') or w.get('mmsi')}",
                "category": "Congestion / Attente maritime",
                "product_category": "MARITIME",
                "series_id": f"MMSI {w.get('mmsi')}",
                "severity": sev,
                "probability": None,  # Agent 1 précise explicitement : pas de probabilité de perturbation
                "impact_value": hrs,
                "impact_unit": "heures d'attente AIS",
                "lost_units_mean": None,
                "fill_rate": None,
                "event_date": str(w.get("start_time") or "")[:10],
                "agent": "Agent 1 — Collecteur-Signaux-Externes",
                "agent_id": "agent1",
            }
        )

    # Matrice des risques 2D calculée uniquement à partir des probabilités et impacts réels de l'Agent 3
    prob_levels = [_band_label(lo, hi, lvl) for lo, hi, lvl in reversed(_threshold_bounds())]
    impact_levels = ["Mineur (<1 $)", "Modéré (1-3 $)", "Significatif (3-10 $)", "Majeur (>=10 $)"]
    matrix_counts = {p: {im: 0 for im in impact_levels} for p in prob_levels}
    for sig in a3.get("stockout_signals", []):
        pb = _prob_band(float(sig["p_stockout"]))
        ib = _impact_band(float(sig["revenue_at_risk"]))
        matrix_counts[pb][ib] += 1

    q = (search or "").strip().lower()
    filtered = []
    for item in risk_items:
        if severity and severity != "ALL" and item["severity"] != severity:
            continue
        if category and category != "ALL" and item["product_category"] != category:
            continue
        if agent_source and agent_source != "ALL" and item["agent_id"] != agent_source:
            continue
        if q and q not in item["title"].lower() and q not in item["series_id"].lower():
            continue
        filtered.append(item)

    severity_rank = {"Critique": 4, "Élevé": 3, "Modéré": 2, "Faible": 1}
    filtered.sort(
        key=lambda x: (
            severity_rank.get(x["severity"], 0),
            x["probability"] if x["probability"] is not None else -1.0,
            x["impact_value"] if x["impact_value"] is not None else 0.0,
        ),
        reverse=True,
    )

    levels = ["Critique", "Élevé", "Modéré", "Faible"]
    # Les niveaux de risque PRODUIT (Agent 3) ne sont pas mélangés avec les événements AIS (Agent 1)
    counts_by_source = {
        src: {lvl: sum(1 for x in risk_items if x["agent_id"] == src and x["severity"] == lvl) for lvl in levels}
        for src in ("agent1", "agent3")
    }
    counts_by_severity = counts_by_source["agent3"]

    total = len(filtered)
    start = max(page - 1, 0) * page_size
    end = start + page_size

    return {
        "counts_by_severity": counts_by_severity,
        "counts_by_source": counts_by_source,
        "risk_thresholds": [{"level": lvl, "min": lo, "max": hi} for lo, hi, lvl in _threshold_bounds()],
        "agent3_risk_distribution": a3.get("metrics", {}).get("risk_distribution", {}),
        "risk_matrix": {
            "probability_axes": prob_levels,
            "impact_axes": impact_levels,
            "cells": matrix_counts,
            "note": "Matrice calculée exclusivement sur les 600 séries simulées par l'Agent 3 (p_stockout vs revenue_at_risk).",
        },
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": filtered[start:end],
    }

"""Construction et validation du contrat JSON de l'Agent 3."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.agent3 import config as cfg

LIMITATIONS = [
    "Les niveaux de stock initiaux, délais fournisseurs et politiques de "
    "réapprovisionnement ne sont pas observés : ils sont posés par hypothèse "
    "(voir 'assumptions') et doivent être remplacés par les données réelles "
    "de l'entreprise.",
    "Le retard est dérivé des durées d'attente AIS (Agent 1) par hypothèse "
    "de transmission ; ce n'est pas un retard logistique officiel (pas d'ETA/ATA).",
    "Les données AIS (année 2016, emprise autour des ports de Los Angeles / "
    "Long Beach) et M5 (ventes Walmart en Californie, Texas et Wisconsin, "
    "prévision du 23/05 au 19/06/2016) couvrent la même année mais pas le même "
    "périmètre : le lien entre attente des navires et livraisons de ces produits "
    "reste un scénario, pas un fait observé.",
    "La prévision de l'Agent 2 couvre un échantillon de 600 séries sur 30 490.",
    "Les probabilités de rupture sont des estimations Monte-Carlo ; elles "
    "dépendent du nombre de réplications et de la graine aléatoire.",
    "Ventes perdues supposées (pas de commandes en retard) ; une seule "
    "perturbation commune à toutes les séries par réplication.",
]


def _clean(obj):
    """Convertit types numpy / NaN en types JSON natifs."""
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if np.isnan(obj) else round(float(obj), 6)
    return obj


def build_payload(signals, metrics, categories, scenario_info, run_info,
                  agent1_meta, forecast_meta):
    """Assemble le contrat de sortie de l'Agent 3."""
    cols = ["series_id", "item_id", "dept_id", "cat_id", "store_id", "state_id",
            "risk_level", "p_stockout", "p_stockout_baseline", "risk_uplift",
            "fill_rate", "fill_rate_baseline", "lost_units_mean", "lost_units_p90",
            "stockout_days_mean", "stockout_date_p10", "stockout_date_p50",
            "stockout_date_p90", "mu_bar", "sell_price", "revenue_at_risk"]
    rows = signals[cols].to_dict(orient="records")
    stockout_signals = []
    for r in rows:
        r["signal_id"] = f"RUPTURE_{r['series_id']}"
        r["signal_type"] = "stockout_risk"
        stockout_signals.append(r)

    md = forecast_meta.get("metadata", {})
    payload = {
        "schema_version": cfg.SCHEMA_VERSION,
        "agent_id": cfg.AGENT_ID,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "agent1_schema_version": agent1_meta.get("schema_version"),
            "agent1_generated_at_utc": agent1_meta.get("generated_at_utc"),
            "agent2_model": md.get("model"),
            "forecast_origin": md.get("forecast_origin"),
            "forecast_start": md.get("forecast_start"),
            "forecast_end": md.get("forecast_end"),
            "forecast_horizon_days": md.get("forecast_horizon_days", cfg.HORIZON_DAYS),
            "scenario": scenario_info,
            "run": run_info,
        },
        "assumptions": {
            "demand_distribution": "Binomiale négative (Poisson-Gamma), moyenne = prévision Agent 2",
            "demand_dispersion_k": cfg.DEMAND_DISPERSION_K,
            "policy": "(s, S), revue quotidienne, ventes perdues",
            "base_lead_time_days": cfg.BASE_LEAD_TIME_DAYS,
            "service_z": cfg.SERVICE_Z,
            "order_cycle_days": cfg.ORDER_CYCLE_DAYS,
            "initial_coverage_days": cfg.INITIAL_COVERAGE_DAYS,
            "pipeline_arrival_day": cfg.PIPELINE_ARRIVAL_DAY,
            "disruption_window_days": cfg.DISRUPTION_WINDOW_DAYS,
            "unit_cost_ratio": cfg.UNIT_COST_RATIO,
        },
        "metrics": metrics,
        "category_signals": categories.to_dict(orient="records"),
        "stockout_signals": stockout_signals,
        "limitations": LIMITATIONS,
        "integration_guidance": {
            "consumer": "Agent 4 - Optimiseur-Contingence",
            "risk_levels": cfg.RISK_ORDER,
            "interpretation": "p_stockout = probabilité d'au moins un jour de rupture sur l'horizon.",
            "dates": "stockout_date_* = jours estimés de première rupture (P10 / médiane / P90) parmi les réplications en rupture.",
            "consumer_action": "Vérifier schema_version et traiter en priorité les séries Élevé / Critique.",
        },
    }
    return _clean(payload)


REQUIRED_KEYS = ["schema_version", "agent_id", "generated_at_utc", "source",
                 "metrics", "stockout_signals", "limitations"]


def validate_payload(payload):
    """Contrôle structurel du contrat. Lève ValueError si invalide."""
    missing = [k for k in REQUIRED_KEYS if k not in payload]
    if missing:
        raise ValueError(f"Contrat Agent 3 incomplet : {missing}")
    for sig in payload["stockout_signals"]:
        p = sig["p_stockout"]
        if p is None or not 0.0 <= p <= 1.0:
            raise ValueError(f"Probabilité invalide pour {sig['series_id']}: {p}")
        if sig["risk_level"] not in cfg.RISK_ORDER:
            raise ValueError(f"Niveau de risque inconnu : {sig['risk_level']}")
    return True


def write_payload(payload, path=None):
    path = Path(path or cfg.AGENT3_SIGNALS_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path

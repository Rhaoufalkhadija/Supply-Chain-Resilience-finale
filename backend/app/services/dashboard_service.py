"""Service de synthèse pour le tableau de bord exécutif (Page 1)."""

import logging
from typing import Any, Dict, List

from backend.app.config import Config
from backend.app.database.db import get_connection
from backend.app.integrations.agent1_adapter import get_congestion_series, load_agent1_payload
from backend.app.integrations.agent2_adapter import load_agent2_payload
from backend.app.integrations.agent3_adapter import (
    get_inventory_summary,
    get_portfolio_stock_curve,
    load_agent3_baseline_payload,
)
from backend.app.integrations.agent4_adapter import load_agent4_payload

logger = logging.getLogger(__name__)


def _maybe_gemini_insight(context_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Génère une synthèse en langage naturel via Gemini uniquement si GEMINI_API_KEY est configurée."""
    if not Config.GEMINI_API_KEY:
        return {"enabled": False, "provider": None, "text": None}
    try:
        from google import genai  # type: ignore

        client = genai.Client(api_key=Config.GEMINI_API_KEY)
        prompt = (
            "Tu es un assistant décisionnel Supply Chain. Résume de manière factuelle et concise "
            "(3 phrases maximum, en français) la situation suivante sans inventer de chiffres :\n"
            f"{context_summary}"
        )
        resp = client.models.generate_content(model=Config.GEMINI_MODEL, contents=prompt)
        return {"enabled": True, "provider": Config.GEMINI_MODEL, "text": resp.text}
    except Exception as exc:
        logger.warning("Gemini API indisponible : %s", exc)
        return {"enabled": False, "provider": None, "text": None}


def get_dashboard_summary() -> Dict[str, Any]:
    a1 = load_agent1_payload()
    a2 = load_agent2_payload()
    a3 = load_agent3_baseline_payload()
    a4 = load_agent4_payload()
    inv = get_inventory_summary()
    congestion = get_congestion_series()

    m1 = a1.get("metrics", {})
    s2 = a2.get("summary", {})
    m3 = a3.get("metrics", {})
    s4 = a4.get("summary", {})

    with get_connection() as conn:
        validated_count = conn.execute(
            "SELECT COUNT(DISTINCT series_id) AS cnt FROM strategy_validations"
        ).fetchone()["cnt"]

    # Évolution du stock agrégé : simulation SimPy réelle du portefeuille (Agent 3), jamais estimée
    curve = get_portfolio_stock_curve()
    stock_evolution = curve["timeline"]
    stock_evolution_source = (
        f"Simulation SimPy (Agent 3) — {curve['n_series']} séries, scénario « {curve['scenario']} », "
        f"{curve['n_runs']} réplications"
    )

    # Répartition des risques (Agent 3)
    risk_dist = m3.get("risk_distribution", {})
    risk_distribution_chart = [
        {"level": lvl, "count": int(risk_dist.get(lvl, 0))}
        for lvl in ["Critique", "Élevé", "Modéré", "Faible"]
    ]

    # Historique mensuel des alertes maritimes (heures de forte activité & attentes >12h)
    monthly_alerts: Dict[str, Dict[str, Any]] = {}
    for d in congestion.get("daily", []):
        month = d["date"][:7]
        b = monthly_alerts.setdefault(
            month, {"month": month, "high_activity_hours": 0, "avg_waiting_pct": 0.0, "days": 0}
        )
        b["high_activity_hours"] += d["high_activity_hours"]
        b["avg_waiting_pct"] += d["avg_waiting_proportion"] * 100.0
        b["days"] += 1

    alert_history_chart = [
        {
            "month": m,
            "high_activity_hours": b["high_activity_hours"],
            "avg_waiting_pct": round(b["avg_waiting_pct"] / max(b["days"], 1), 2),
        }
        for m, b in sorted(monthly_alerts.items())
    ]

    # Résumé des perturbations maritimes (Agent 1)
    maritime_disruptions_chart = [
        {
            "indicator": r["indicator"],
            "label": r["indicator"].replace("_", " ").capitalize(),
            "value": r["value"],
            "unit": r["unit"],
        }
        for r in a1.get("risk_indicators", [])
        if r["indicator"] in {
            "waiting_sequences_at_anchor",
            "waiting_sequences_moored",
            "waiting_sequences_low_speed_other_status",
            "high_activity_hours",
            "hours_without_ais_messages",
        }
    ]

    # Dernières alertes réelles combinées (Agent 3 risques élevés/critiques + Agent 1 longues attentes au mouillage)
    recent_alerts: List[Dict[str, Any]] = []
    for sig in a3.get("stockout_signals", []):
        if sig.get("risk_level") in ("Critique", "Élevé"):
            recent_alerts.append(
                {
                    "id": sig["signal_id"],
                    "source": "Agent 3 (SimPy)",
                    "severity": sig["risk_level"],
                    "title": f"Risque de rupture — {sig['series_id']}",
                    "detail": f"P(rupture) {sig['p_stockout']:.0%} | Pertes espérées {sig['lost_units_mean']:.2f} u.",
                    "date": sig.get("stockout_date_p50") or a3.get("generated_at_utc", "")[:10],
                }
            )
    long_waits = sorted(
        (w for w in a1.get("waiting_signals", []) if w.get("waiting_category") == "at_anchor"),
        key=lambda x: float(x.get("estimated_duration") or 0.0),
        reverse=True,
    )[:6]
    for w in long_waits:
        hrs = round(float(w.get("estimated_duration") or 0.0) / 60.0, 1)
        recent_alerts.append(
            {
                "id": f"AIS_{w.get('signal_id')}",
                "source": "Agent 1 (AIS)",
                "severity": "Élevé" if hrs >= 24 else "Modéré",
                "title": f"Attente au mouillage — {w.get('vessel_name') or w.get('mmsi')}",
                "detail": f"Durée estimée {hrs} h | MMSI {w.get('mmsi')}",
                "date": str(w.get("start_time") or "")[:10],
            }
        )

    # Synthèse décisionnelle factuelle
    best_opt = s4.get("best_global_option", {})
    insights = {
        "risk_headline": (
            f"{m3.get('n_series_high_or_critical', 0)} séries en risque Élevé/Critique et "
            f"{risk_dist.get('Modéré', 0)} en risque Modéré sur {m3.get('n_series', 0)} séries "
            f"(taux de service portefeuille : {m3.get('portfolio_fill_rate', 0):.1%})."
        ),
        "maritime_headline": (
            f"{m1.get('waiting_sequence_count', 0):,} séquences d'attente AIS détectées ; "
            f"{m1.get('congestion_hour_count', 0):,} heures de trafic analysées et "
            f"{m1.get('anomaly_record_count', 0):,} anomalies Isolation Forest.".replace(",", " ")
        ),
        "recommendation_headline": (
            f"L'Agent 4 recommande {s4.get('n_series_with_action', 0)} actions ciblées "
            f"(évitant {s4.get('expected_lost_units_avoided', 0):.1f} unités perdues) ; "
            f"meilleure stratégie globale : {best_opt.get('label', 'Non disponible')}."
        ),
        "gemini": _maybe_gemini_insight({"agent3": m3, "agent4": s4, "agent1": m1}),
    }

    return {
        "kpis": {
            "total_inventory": {
                "value": inv["initial_inventory_estimate"]["total_units"],
                "unit": "unités",
                "note": "Stock initial théorique (hypothèse Agent 3)",
            },
            "forecasted_demand": {
                "value": s2.get("total_predicted_sales"),
                "unit": "unités (28 j)",
                "daily_avg": s2.get("average_daily_predicted_sales"),
            },
            "active_risks": {
                "value": s4.get("n_series_analysed"),
                "high_or_critical": m3.get("n_series_high_or_critical"),
                "unit": "séries >= Modéré",
            },
            "detected_maritime_signals": {
                "value": m1.get("waiting_sequence_count"),
                "anomalies": m1.get("anomaly_record_count"),
                "unit": "séquences d'attente",
            },
            "potential_stockouts": {
                "value": round(float(m3.get("expected_lost_units", 0.0)), 1),
                "revenue_at_risk": round(float(m3.get("expected_revenue_at_risk", 0.0)), 2),
                "unit": "unités perdues espérées",
            },
            "active_recommendations": {
                "value": s4.get("n_series_with_action"),
                "validated": validated_count,
                "unit": "actions recommandées",
            },
        },
        "charts": {
            "demand_evolution": a2.get("daily_forecasts", []),
            "stock_evolution": stock_evolution,
            "stock_evolution_source": stock_evolution_source,
            "risk_distribution": risk_distribution_chart,
            "alert_history": alert_history_chart,
            "maritime_disruptions": maritime_disruptions_chart,
            "category_risks": a3.get("category_signals", []),
        },
        "recent_alerts": recent_alerts[:12],
        "ai_insights": insights,
        "generated_at": {
            "agent1": a1.get("generated_at_utc"),
            "agent2": a2.get("metadata", {}).get("generated_at"),
            "agent3": a3.get("generated_at_utc"),
            "agent4": a4.get("generated_at_utc"),
        },
    }

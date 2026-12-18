"""Adaptateur d'intégration pour l'Agent 1 (Collecteur-Signaux-Externes)."""

import json
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.config import Config
from backend.app.database.db import log_agent_event
from src.agent1 import config as cfg1
from src.agent1.agent import run_agent1

_LOCK = threading.Lock()
_CACHE: Dict[str, Any] = {"mtime": None, "payload": None, "index": None}


class MissingAgentDataError(FileNotFoundError):
    """Erreur explicite lorsqu'un fichier attendu par l'agent est absent."""

    def __init__(self, message: str, missing_files: Optional[List[str]] = None):
        super().__init__(message)
        self.missing_files = missing_files or []


def _classify_wait_band(minutes: Optional[float]) -> str:
    if minutes is None:
        return "Inconnu"
    hours = float(minutes) / 60.0
    if hours >= 12.0:
        return ">12h (Élevé)"
    if hours >= 4.0:
        return "4-12h (Modéré)"
    return "<4h (Court)"


def _wait_risk_level(sig: Dict[str, Any]) -> str:
    dur = sig.get("estimated_duration")
    if dur is None:
        return "Faible"
    hours = float(dur) / 60.0
    cat = sig.get("waiting_category")
    if cat == "at_anchor" and hours >= 24.0:
        return "Critique"
    if hours >= 12.0:
        return "Élevé"
    if hours >= 4.0:
        return "Modéré"
    return "Faible"


def _build_index(payload: Dict[str, Any]) -> Dict[str, Any]:
    waiting = payload.get("waiting_signals", [])
    congestion = payload.get("congestion_signals", [])
    anomalies = payload.get("anomaly_signals", [])

    # Agrégation quotidienne de la congestion et des attentes pour les graphiques
    daily_congestion: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "date": "",
            "hours": 0,
            "high_activity_hours": 0,
            "ais_messages": 0,
            "vessels_sum": 0,
            "waiting_prop_sum": 0.0,
        }
    )
    for row in congestion:
        ts = str(row.get("timestamp") or "")
        day = ts[:10]
        if not day:
            continue
        bucket = daily_congestion[day]
        bucket["date"] = day
        bucket["hours"] += 1
        if row.get("high_activity"):
            bucket["high_activity_hours"] += 1
        bucket["ais_messages"] += int(row.get("ais_message_count") or 0)
        bucket["vessels_sum"] += int(row.get("distinct_vessels") or 0)
        bucket["waiting_prop_sum"] += float(row.get("waiting_proportion") or 0.0)

    daily_series = []
    for day in sorted(daily_congestion.keys()):
        b = daily_congestion[day]
        hrs = max(b["hours"], 1)
        daily_series.append(
            {
                "date": day,
                "hours": b["hours"],
                "high_activity_hours": b["high_activity_hours"],
                "ais_messages": b["ais_messages"],
                "avg_distinct_vessels": round(b["vessels_sum"] / hrs, 2),
                "avg_waiting_proportion": round(b["waiting_prop_sum"] / hrs, 4),
            }
        )

    waiting_by_cat = Counter(w.get("waiting_category") or "inconnu" for w in waiting)
    waiting_by_band = Counter(_classify_wait_band(w.get("estimated_duration")) for w in waiting)
    anomaly_by_status = Counter(a.get("navigation_status") or "inconnu" for a in anomalies)

    # Top navires en attente (cumul durée estimée)
    vessel_stats: Dict[str, Dict[str, Any]] = {}
    for w in waiting:
        mmsi = str(w.get("mmsi") or "")
        if not mmsi:
            continue
        entry = vessel_stats.setdefault(
            mmsi,
            {
                "mmsi": mmsi,
                "vessel_name": w.get("vessel_name") or "Inconnu",
                "waiting_count": 0,
                "total_wait_hours": 0.0,
                "max_wait_hours": 0.0,
                "categories": set(),
            },
        )
        dur_h = float(w.get("estimated_duration") or 0.0) / 60.0
        entry["waiting_count"] += 1
        entry["total_wait_hours"] += dur_h
        entry["max_wait_hours"] = max(entry["max_wait_hours"], dur_h)
        if w.get("waiting_category"):
            entry["categories"].add(w["waiting_category"])
        if entry["vessel_name"] == "Inconnu" and w.get("vessel_name"):
            entry["vessel_name"] = w["vessel_name"]

    top_vessels = sorted(
        (
            {
                "mmsi": v["mmsi"],
                "vessel_name": v["vessel_name"],
                "waiting_count": v["waiting_count"],
                "total_wait_hours": round(v["total_wait_hours"], 2),
                "max_wait_hours": round(v["max_wait_hours"], 2),
                "categories": sorted(v["categories"]),
            }
            for v in vessel_stats.values()
        ),
        key=lambda x: x["total_wait_hours"],
        reverse=True,
    )[:25]

    return {
        "daily_congestion": daily_series,
        "waiting_by_category": dict(waiting_by_cat),
        "waiting_by_duration_band": dict(waiting_by_band),
        "anomaly_by_nav_status": dict(anomaly_by_status.most_common(12)),
        "top_vessels": top_vessels,
    }


def load_agent1_payload() -> Dict[str, Any]:
    """Charge et met en cache outputs/agent1/agent1_signals.json."""
    path = Config.OUTPUTS_DIR / "agent1" / "agent1_signals.json"
    if not path.exists():
        raise MissingAgentDataError(
            f"Fichier de sortie Agent 1 introuvable : {path}",
            missing_files=[str(path.relative_to(Config.PROJECT_ROOT))],
        )

    mtime = path.stat().st_mtime
    with _LOCK:
        if _CACHE["payload"] is not None and _CACHE["mtime"] == mtime:
            return _CACHE["payload"]

        with path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        _CACHE["payload"] = payload
        _CACHE["mtime"] = mtime
        _CACHE["index"] = _build_index(payload)
        return payload


def _get_index() -> Dict[str, Any]:
    load_agent1_payload()
    return _CACHE["index"]


def get_maritime_summary() -> Dict[str, Any]:
    payload = load_agent1_payload()
    idx = _get_index()
    return {
        "agent_id": payload.get("agent_id"),
        "schema_version": payload.get("schema_version"),
        "generated_at_utc": payload.get("generated_at_utc"),
        "source": payload.get("source"),
        "metrics": payload.get("metrics"),
        "risk_indicators": payload.get("risk_indicators", []),
        "corrected_risk_indicators": payload.get("corrected_risk_indicators", []),
        "waiting_by_category": idx["waiting_by_category"],
        "waiting_by_duration_band": idx["waiting_by_duration_band"],
        "anomaly_by_nav_status": idx["anomaly_by_nav_status"],
        "top_vessels": idx["top_vessels"],
        "limitations": payload.get("limitations", []),
        "integration_guidance": payload.get("integration_guidance", {}),
    }


def get_waiting_signals(
    category: Optional[str] = None,
    confidence: Optional[str] = None,
    risk_level: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    payload = load_agent1_payload()
    signals = payload.get("waiting_signals", [])
    q = (search or "").strip().lower()

    filtered = []
    for s in signals:
        if category and category != "ALL" and s.get("waiting_category") != category:
            continue
        if confidence and confidence != "ALL" and s.get("confidence_level") != confidence:
            continue
        rl = _wait_risk_level(s)
        if risk_level and risk_level != "ALL" and rl != risk_level:
            continue
        start_day = str(s.get("start_time") or "")[:10]
        if date_from and start_day and start_day < date_from:
            continue
        if date_to and start_day and start_day > date_to:
            continue
        if q:
            mmsi = str(s.get("mmsi") or "").lower()
            vname = str(s.get("vessel_name") or "").lower()
            if q not in mmsi and q not in vname:
                continue
        item = dict(s)
        item["estimated_duration_hours"] = (
            round(float(s["estimated_duration"]) / 60.0, 2)
            if s.get("estimated_duration") is not None
            else None
        )
        item["heuristic_wait_level"] = rl
        filtered.append(item)

    filtered.sort(key=lambda x: x.get("estimated_duration") or 0.0, reverse=True)
    total = len(filtered)
    start = max(page - 1, 0) * page_size
    end = start + page_size

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": filtered[start:end],
    }


def get_anomalies(
    method: Optional[str] = None,
    nav_status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    payload = load_agent1_payload()
    anomalies = payload.get("anomaly_signals", [])
    q = (search or "").strip().lower()

    filtered = []
    for a in anomalies:
        if method == "ml" and not a.get("is_ml_anomaly"):
            continue
        if method == "rule" and not a.get("is_rule_anomaly"):
            continue
        if nav_status and nav_status != "ALL" and a.get("navigation_status") != nav_status:
            continue
        day = str(a.get("timestamp") or "")[:10]
        if date_from and day and day < date_from:
            continue
        if date_to and day and day > date_to:
            continue
        if q and q not in str(a.get("mmsi") or "").lower():
            continue
        filtered.append(a)

    # Trier par score Isolation Forest le plus négatif (anomalie la plus prononcée)
    filtered.sort(key=lambda x: float(x.get("iforest_score") or 0.0))
    total = len(filtered)
    start = max(page - 1, 0) * page_size
    end = start + page_size

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": filtered[start:end],
    }


def get_congestion_series(
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    high_activity_only: bool = False,
) -> Dict[str, Any]:
    payload = load_agent1_payload()
    idx = _get_index()
    daily = idx["daily_congestion"]
    if date_from:
        daily = [d for d in daily if d["date"] >= date_from]
    if date_to:
        daily = [d for d in daily if d["date"] <= date_to]
    if high_activity_only:
        daily = [d for d in daily if d["high_activity_hours"] > 0]

    # Top 20 heures de congestion les plus intenses
    top_hours = sorted(
        payload.get("congestion_signals", []),
        key=lambda x: int(x.get("distinct_vessels") or 0),
        reverse=True,
    )[:20]

    return {
        "daily": daily,
        "top_hours": top_hours,
        "total_hours": len(payload.get("congestion_signals", [])),
    }


def get_map_points(
    kind: str = "all",
    category: Optional[str] = None,
    limit: int = 350,
) -> Dict[str, Any]:
    """Fournit des coordonnées géographiques réelles (échantillon borné pour Leaflet)."""
    payload = load_agent1_payload()
    geo = payload.get("source", {}).get("geographic_area")
    points: List[Dict[str, Any]] = []

    if kind in ("all", "waiting"):
        waits = [
            w for w in payload.get("waiting_signals", [])
            if w.get("latitude") is not None and w.get("longitude") is not None
            and (not category or category == "ALL" or w.get("waiting_category") == category)
        ]
        waits.sort(key=lambda x: float(x.get("estimated_duration") or 0.0), reverse=True)
        cap = limit if kind == "waiting" else limit // 2
        for w in waits[:cap]:
            points.append(
                {
                    "type": "waiting",
                    "signal_id": w.get("signal_id"),
                    "mmsi": w.get("mmsi"),
                    "vessel_name": w.get("vessel_name") or "Inconnu",
                    "waiting_category": w.get("waiting_category"),
                    "estimated_duration_hours": round(float(w.get("estimated_duration") or 0.0) / 60.0, 2),
                    "confidence_level": w.get("confidence_level"),
                    "risk_level": _wait_risk_level(w),
                    "start_time": w.get("start_time"),
                    "latitude": w.get("latitude"),
                    "longitude": w.get("longitude"),
                }
            )

    if kind in ("all", "anomalies"):
        anoms = [
            a for a in payload.get("anomaly_signals", [])
            if a.get("latitude") is not None and a.get("longitude") is not None
        ]
        anoms.sort(key=lambda x: float(x.get("iforest_score") or 0.0))
        cap = limit if kind == "anomalies" else limit // 2
        for a in anoms[:cap]:
            points.append(
                {
                    "type": "anomaly",
                    "signal_id": a.get("signal_id"),
                    "mmsi": a.get("mmsi"),
                    "iforest_score": a.get("iforest_score"),
                    "speed_over_ground": a.get("speed_over_ground"),
                    "navigation_status": a.get("navigation_status"),
                    "detection_methods": a.get("detection_methods", []),
                    "timestamp": a.get("timestamp"),
                    "latitude": a.get("latitude"),
                    "longitude": a.get("longitude"),
                }
            )

    return {"geographic_area": geo, "count": len(points), "points": points}


def execute_agent1_upstream() -> Dict[str, Any]:
    """Tente de réexécuter l'Agent 1 depuis ses fichiers intermédiaires."""
    t0 = time.perf_counter()
    required = [
        cfg1.WAITING_SEQUENCES_FILE,
        cfg1.ANOMALIES_FILE,
        cfg1.CONGESTION_HOURLY_FILE,
        cfg1.MARITIME_RISK_INDICATORS_FILE,
        cfg1.CLEANED_AIS_FILE,
    ]
    missing = [str(p.relative_to(Config.PROJECT_ROOT)) for p in required if not p.exists()]
    if missing:
        msg = (
            "Impossible de réexécuter l'Agent 1 depuis les données intermédiaires : "
            f"fichier(s) manquant(s) : {', '.join(missing)}. "
            "Les signaux pré-calculés outputs/agent1/agent1_signals.json restent consultables."
        )
        log_agent_event(
            "agent1",
            "run_upstream",
            "warning",
            msg,
            duration_ms=int((time.perf_counter() - t0) * 1000),
            details={"missing_files": missing},
        )
        raise MissingAgentDataError(msg, missing_files=missing)

    payload = run_agent1()
    with _LOCK:
        _CACHE["payload"] = payload
        _CACHE["mtime"] = Path(cfg1.AGENT1_SIGNALS_FILE).stat().st_mtime
        _CACHE["index"] = _build_index(payload)
    dur = int((time.perf_counter() - t0) * 1000)
    log_agent_event("agent1", "run_upstream", "success", "Agent 1 réexécuté avec succès.", duration_ms=dur)
    return {"status": "completed", "duration_ms": dur, "metrics": payload.get("metrics")}


def get_agent1_status() -> Dict[str, Any]:
    out_path = Config.OUTPUTS_DIR / "agent1" / "agent1_signals.json"
    cleaned_exists = cfg1.CLEANED_AIS_FILE.exists() or (Config.DATA_DIR / "processed" / "cleaned_ais.csv").exists()
    raw_ais_exists = cfg1.AIS_SOURCE_FILE.exists()
    if out_path.exists():
        payload = load_agent1_payload()
        return {
            "agent_id": "agent1",
            "name": "External Signals Collector",
            "french_name": "Agent 1 — Collecteur-Signaux-Externes",
            "status": "ready",
            "output_available": True,
            "can_recompute_upstream": cleaned_exists,
            "raw_dataset_available": raw_ais_exists,
            "last_run": payload.get("generated_at_utc"),
            "metrics": payload.get("metrics"),
            "missing_files": ([] if cleaned_exists else ["outputs/agent1/cleaned_ais.csv"])
            + ([] if raw_ais_exists else ["data/ais/1499365.csv"]),
        }
    return {
        "agent_id": "agent1",
        "name": "External Signals Collector",
        "french_name": "Agent 1 — Collecteur-Signaux-Externes",
        "status": "missing_output",
        "output_available": False,
        "can_recompute_upstream": cleaned_exists,
        "raw_dataset_available": raw_ais_exists,
        "last_run": None,
        "metrics": None,
        "missing_files": ["outputs/agent1/agent1_signals.json"],
    }

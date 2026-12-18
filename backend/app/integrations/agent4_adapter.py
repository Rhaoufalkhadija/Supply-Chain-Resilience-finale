"""Adaptateur d'intégration pour l'Agent 4 (Optimiseur-Contingence)."""

import json
import time
from typing import Any, Dict, List, Optional

import numpy as np

from backend.app.config import Config
from backend.app.database.db import get_connection, log_agent_event, utc_now_iso
from backend.app.integrations.agent3_adapter import _summarize_paths, get_base_agent
from src.agent3 import config as cfg3
from src.agent3.simulator import Intervention, run_monte_carlo
from src.agent4 import config as cfg4
from src.agent4.agent import ContingencyOptimizerAgent
from src.agent4.costs import compute_costs
from backend.app.orchestration.locks import AGENT_RUN_LOCK
from src.agent4.reporting import _clean

_CACHE: Dict[str, Any] = {"mtime": None, "payload": None}


def load_agent4_payload() -> Dict[str, Any]:
    path = Config.OUTPUTS_DIR / "agent4" / "agent4_recommendations.json"
    if not path.exists():
        raise FileNotFoundError(f"Contrat Agent 4 introuvable : {path}")
    mtime = path.stat().st_mtime
    if _CACHE["payload"] is not None and _CACHE["mtime"] == mtime:
        return _CACHE["payload"]
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    _CACHE["payload"] = payload
    _CACHE["mtime"] = mtime
    return payload


def _get_validations_map() -> Dict[str, Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM strategy_validations ORDER BY id DESC"
        ).fetchall()
    mapping: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        d = dict(r)
        key = d["series_id"]
        if key not in mapping:
            mapping[key] = d
    return mapping


def get_recommendations(
    family: Optional[str] = None,
    category: Optional[str] = None,
    action_only: bool = False,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    payload = load_agent4_payload()
    validations = _get_validations_map()
    recs = payload.get("recommendations", [])
    q = (search or "").strip().lower()

    # Avantages et limites documentés par famille de stratégie (issus de config.py & reporting.py)
    option_details = {
        opt["id"]: {
            "id": opt["id"],
            "family": opt["family"],
            "family_label": opt["family_label"],
            "label": opt["label"],
            "iv": opt["iv"],
            "premium_pipeline": opt["premium_pipeline"],
            "premium_window": opt["premium_window"],
            "premium_emergency": opt["premium_emergency"],
            "fixed_cost": opt["fixed_cost"],
        }
        for opt in cfg4.OPTIONS
    }

    filtered = []
    for r in recs:
        if family and family != "ALL" and r.get("recommended_family") != family:
            continue
        if category and category != "ALL" and r.get("cat_id") != category:
            continue
        if action_only and r.get("recommended_option") == "S0":
            continue
        if q and q not in str(r.get("series_id", "")).lower() and q not in str(r.get("item_id", "")).lower():
            continue
        item = dict(r)
        val = validations.get(r["series_id"])
        item["validated"] = val is not None
        item["validation"] = val
        filtered.append(item)

    total = len(filtered)
    start = max(page - 1, 0) * page_size
    end = start + page_size

    with get_connection() as conn:
        val_rows = conn.execute(
            "SELECT * FROM strategy_validations ORDER BY id DESC LIMIT 50"
        ).fetchall()

    return {
        "agent_id": payload.get("agent_id"),
        "generated_at_utc": payload.get("generated_at_utc"),
        "source": payload.get("source"),
        "summary": payload.get("summary"),
        "strategy_comparison": payload.get("strategy_comparison", []),
        "options_catalog": list(option_details.values()),
        "limitations": payload.get("limitations", []),
        "integration_guidance": payload.get("integration_guidance", {}),
        "validations_history": [dict(v) for v in val_rows],
        "validated_count": len(validations),
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": filtered[start:end],
    }


def simulate_strategy(
    option_id: str,
    series_id: Optional[str] = None,
    cat_id: Optional[str] = None,
    scenario: str = "ais",
    delay_days: Optional[float] = None,
    n_runs: int = 100,
) -> Dict[str, Any]:
    """Teste une stratégie de l'Agent 4 directement avec le moteur SimPy de l'Agent 3."""
    t0 = time.perf_counter()
    opt = next((o for o in cfg4.OPTIONS if o["id"] == option_id), None)
    if opt is None:
        raise ValueError(f"Stratégie inconnue : {option_id}")

    agent3 = get_base_agent()
    table = agent3.table

    selected_indices: List[int] = []
    for idx, row in enumerate(table.itertuples(index=False)):
        if series_id and row.series_id != series_id:
            continue
        if cat_id and cat_id != "ALL" and row.cat_id != cat_id:
            continue
        selected_indices.append(idx)

    if not selected_indices:
        raise ValueError("Aucune série trouvée pour tester la stratégie.")

    # Si aucune série spécifique n'est ciblée et qu'on teste le portefeuille, on cible les séries à risque >= Modéré (comme l'Agent 4)
    if not series_id and not cat_id:
        a4 = load_agent4_payload()
        at_risk_ids = {r["series_id"] for r in a4.get("recommendations", [])}
        risk_indices = [i for i in selected_indices if agent3.specs[i].series_id in at_risk_ids]
        if risk_indices:
            selected_indices = risk_indices

    specs = [agent3.specs[i] for i in selected_indices]
    sub_table = table.iloc[selected_indices].reset_index(drop=True)
    seed = cfg3.RANDOM_SEED

    if delay_days is not None:
        scn_spec = {"kind": "fixed", "delay_days": float(delay_days), "label": f"Retard fixe {delay_days}j"}
    else:
        scn_name = scenario if scenario in cfg3.SCENARIOS else cfg3.DEFAULT_SCENARIO
        scn_spec = cfg3.SCENARIOS[scn_name]

    delays = agent3.delay_model.sample(scn_spec, n_runs, np.random.default_rng(seed + 1))

    if len(specs) <= 5:
        record_ids = tuple(sp.series_id for sp in specs)
    else:
        top_specs = sorted(specs, key=lambda s: s.mu_bar, reverse=True)[:5]
        record_ids = tuple(sp.series_id for sp in top_specs)

    s0_opt = cfg4.OPTIONS[0]
    res_before = run_monte_carlo(
        specs,
        delays,
        n_runs=n_runs,
        seed=seed,
        series_index=selected_indices,
        record_paths_for=record_ids,
    )
    costs_before = compute_costs(res_before.summary, sub_table, s0_opt)

    iv = Intervention(**opt["iv"])
    ivs = {s.series_id: iv for s in specs} if opt["iv"] else {}
    res_after = run_monte_carlo(
        specs,
        delays,
        n_runs=n_runs,
        seed=seed,
        interventions=ivs,
        series_index=selected_indices,
        record_paths_for=record_ids,
    )
    costs_after = compute_costs(res_after.summary, sub_table, opt)

    dem_tot = float(res_before.demand.sum())
    lost_before = float(res_before.lost.sum())
    lost_after = float(res_after.lost.sum())
    fill_before = 1.0 - lost_before / max(dem_tot, 1e-9)
    fill_after = 1.0 - lost_after / max(dem_tot, 1e-9)

    cost_total_before = float(costs_before["cost_total"].sum())
    cost_total_after = float(costs_after["cost_total"].sum())

    stock_paths = _summarize_paths(res_after.paths, res_before.paths, agent3.dates)
    # Renommer nominal_* -> before_* pour clarté (S0 sans action vs Stratégie testée)
    comparison_paths = [
        {
            "day_index": p["day_index"],
            "date": p["date"],
            "before_mean": p["nominal_mean"],
            "after_mean": p["scenario_mean"],
            "after_p10": p["scenario_p10"],
            "after_p90": p["scenario_p90"],
        }
        for p in stock_paths
    ]

    dur = int((time.perf_counter() - t0) * 1000)
    log_agent_event(
        "agent4",
        "simulate_strategy",
        "success",
        f"Stratégie {opt['id']} testée sur {len(specs)} série(s) avec SimPy ({n_runs} runs).",
        duration_ms=dur,
        details={"option_id": opt["id"], "series_id": series_id, "cat_id": cat_id},
    )

    return _clean(
        {
            "option": {
                "id": opt["id"],
                "family": opt["family"],
                "family_label": opt["family_label"],
                "label": opt["label"],
                "iv": opt["iv"],
            },
            "scope": {
                "series_id": series_id,
                "cat_id": cat_id or "ALL",
                "n_series": len(specs),
                "scenario": scn_spec.get("label"),
                "n_runs": n_runs,
            },
            "before": {
                "fill_rate": fill_before,
                "mean_p_stockout": float(res_before.summary["p_stockout"].mean()),
                "expected_lost_units": float(res_before.summary["lost_units_mean"].sum()),
                "cost_holding": float(costs_before["cost_holding"].sum()),
                "cost_stockout": float(costs_before["cost_stockout"].sum()),
                "cost_strategy": float(costs_before["cost_strategy"].sum()),
                "cost_total": cost_total_before,
            },
            "after": {
                "fill_rate": fill_after,
                "mean_p_stockout": float(res_after.summary["p_stockout"].mean()),
                "expected_lost_units": float(res_after.summary["lost_units_mean"].sum()),
                "cost_holding": float(costs_after["cost_holding"].sum()),
                "cost_stockout": float(costs_after["cost_stockout"].sum()),
                "cost_strategy": float(costs_after["cost_strategy"].sum()),
                "cost_total": cost_total_after,
            },
            "net_gain": cost_total_before - cost_total_after,
            "lost_units_avoided": float(
                res_before.summary["lost_units_mean"].sum()
                - res_after.summary["lost_units_mean"].sum()
            ),
            "stock_paths": comparison_paths,
            "duration_ms": dur,
        }
    )


def run_agent4_optimizer(n_runs: int = 50, scenario: str = "ais") -> Dict[str, Any]:
    """Exécute RÉELLEMENT l'Agent 3 puis l'Agent 4 (sans écraser les fichiers de sortie officiels)."""
    t0 = time.perf_counter()
    with AGENT_RUN_LOCK:
        agent3 = get_base_agent()
        p3 = agent3.run(scenario=scenario, n_runs=n_runs, write=False)
        p4 = ContingencyOptimizerAgent(upstream=agent3).run(agent3_payload=p3, write=False)
    dur = int((time.perf_counter() - t0) * 1000)
    log_agent_event(
        "agent4", "optimize", "success",
        f"Optimiseur exécuté : {p4['summary']['n_series_analysed']} séries analysées, "
        f"{p4['summary']['n_series_with_action']} actions recommandées ({n_runs} réplications).",
        duration_ms=dur, details={"scenario": scenario, "n_runs": n_runs},
    )
    return {"status": "completed", "duration_ms": dur, "summary": p4["summary"]}


def validate_strategy(
    series_id: str,
    option_id: Optional[str] = None,
    notes: str = "",
    workflow_run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Enregistre la validation utilisateur d'une recommandation (sans action fournisseur externe)."""
    payload = load_agent4_payload()
    rec = next(
        (r for r in payload.get("recommendations", []) if r["series_id"] == series_id),
        None,
    )

    if option_id is None and rec is not None:
        option_id = rec["recommended_option"]
    if not option_id:
        raise ValueError("option_id requis pour valider une recommandation.")

    opt = next((o for o in cfg4.OPTIONS if o["id"] == option_id), None)
    if opt is None:
        raise ValueError(f"Stratégie inconnue : {option_id}")

    if rec is None and series_id != "PORTFOLIO_GLOBAL":
        raise KeyError(f"Série introuvable dans les recommandations de l'Agent 4 : {series_id}")

    created_at = utc_now_iso()
    fill_before = rec.get("fill_rate_before") if rec else None
    fill_after = rec.get("fill_rate_after") if rec else None
    gain = rec.get("gain") if rec else None

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO strategy_validations (
                created_at, series_id, option_id, option_label, family,
                fill_rate_before, fill_rate_after, gain, notes, status, workflow_run_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'validated', ?)
            """,
            (
                created_at,
                series_id,
                opt["id"],
                opt["label"],
                opt["family"],
                fill_before,
                fill_after,
                gain,
                notes,
                workflow_run_id,
            ),
        )
        val_id = cur.lastrowid

    log_agent_event(
        "agent4",
        "validate_strategy",
        "success",
        f"Recommandation {opt['id']} validée par l'utilisateur pour {series_id}.",
        details={"validation_id": val_id, "series_id": series_id, "option_id": opt["id"]},
    )

    return {
        "id": val_id,
        "created_at": created_at,
        "series_id": series_id,
        "option_id": opt["id"],
        "option_label": opt["label"],
        "family": opt["family"],
        "fill_rate_before": fill_before,
        "fill_rate_after": fill_after,
        "gain": gain,
        "notes": notes,
        "status": "validated",
    }


def get_agent4_status() -> Dict[str, Any]:
    rec_exists = cfg4.AGENT4_RECOMMENDATIONS_FILE.exists()
    a3_exists = cfg3.AGENT3_SIGNALS_FILE.exists()
    if rec_exists:
        payload = load_agent4_payload()
        return {
            "agent_id": "agent4",
            "name": "Contingency Optimizer",
            "french_name": "Agent 4 — Optimiseur-Contingence",
            "status": "ready",
            "output_available": True,
            "can_run": True,
            "last_run": payload.get("generated_at_utc"),
            "metrics": payload.get("summary"),
            "missing_files": [],
        }
    return {
        "agent_id": "agent4",
        "name": "Contingency Optimizer",
        "french_name": "Agent 4 — Optimiseur-Contingence",
        "status": "ready" if a3_exists else "blocked",
        "output_available": False,
        "can_run": a3_exists,
        "last_run": None,
        "metrics": None,
        "missing_files": [str(cfg4.AGENT4_RECOMMENDATIONS_FILE.relative_to(Config.PROJECT_ROOT))],
    }

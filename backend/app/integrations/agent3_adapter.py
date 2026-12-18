"""Adaptateur d'intégration pour l'Agent 3 (Simulateur-Rupture SimPy)."""

import json
import threading
import time
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from backend.app.config import Config
from backend.app.database.db import get_connection, log_agent_event, utc_now_iso
from src.agent3 import config as cfg3
from src.agent3.agent import RuptureSimulatorAgent
from src.agent3.risk_metrics import build_signal_table, category_summary, portfolio_metrics
from src.agent3.signal_generator import _clean
from src.agent3.simulator import run_monte_carlo

_LOCK = threading.Lock()
_BASE_AGENT: Optional[RuptureSimulatorAgent] = None
_BASELINE_CACHE: Dict[str, Any] = {"mtime": None, "payload": None}
_CURVE_LOCK = threading.Lock()
_CURVE_CACHE: Dict[str, Any] = {"key": None, "value": None}


def get_base_agent() -> RuptureSimulatorAgent:
    """Initialise et met en cache une instance de RuptureSimulatorAgent."""
    global _BASE_AGENT
    with _LOCK:
        if _BASE_AGENT is None:
            _BASE_AGENT = RuptureSimulatorAgent().initialize()
        return _BASE_AGENT


def load_agent3_baseline_payload() -> Dict[str, Any]:
    """Charge outputs/agent3/agent3_rupture_signals.json si disponible."""
    path = Config.OUTPUTS_DIR / "agent3" / "agent3_rupture_signals.json"
    if not path.exists():
        raise FileNotFoundError(f"Contrat Agent 3 introuvable : {path}")
    mtime = path.stat().st_mtime
    if _BASELINE_CACHE["payload"] is not None and _BASELINE_CACHE["mtime"] == mtime:
        return _BASELINE_CACHE["payload"]
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    _BASELINE_CACHE["payload"] = payload
    _BASELINE_CACHE["mtime"] = mtime
    return payload


def get_portfolio_stock_curve(n_runs: int = 40) -> Dict[str, Any]:
    """Évolution RÉELLE du stock agrégé du portefeuille (moteur SimPy de l'Agent 3).

    Rejoue le scénario de la dernière sortie officielle de l'Agent 3 (mêmes graines et
    mêmes retards) sur les 600 séries et somme les stocks ; comparaison avec le nominal.
    """
    payload = load_agent3_baseline_payload()
    key = (payload.get("generated_at_utc"), n_runs)
    with _CURVE_LOCK:
        if _CURVE_CACHE["key"] == key:
            return _CURVE_CACHE["value"]
        agent = get_base_agent()
        run = payload["source"]["run"]
        scn = payload["source"]["scenario"]
        mult = scn.get("demand_multiplier", 1.0)
        delays = agent.delay_model.sample(scn["spec"], n_runs, np.random.default_rng(run["seed"] + 1))
        ids = tuple(sp.series_id for sp in agent.specs)
        base = run_monte_carlo(agent.specs, np.zeros(n_runs), seed=run["seed"],
                               demand_multiplier=mult, record_paths_for=ids)
        scen = run_monte_carlo(agent.specs, delays, seed=run["seed"],
                               demand_multiplier=mult, record_paths_for=ids)
        value = {
            "timeline": _summarize_paths(scen.paths, base.paths, agent.dates),
            "n_runs": n_runs,
            "n_series": len(ids),
            "scenario": scn.get("scenario"),
        }
        _CURVE_CACHE.update({"key": key, "value": value})
        return value


def get_inventory_summary() -> Dict[str, Any]:
    """Retourne la synthèse des stocks simulés et risques de rupture existants."""
    payload = load_agent3_baseline_payload()
    agent = get_base_agent()
    initial_total_stock = float(sum(sp.on_hand0 for sp in agent.specs))
    initial_by_cat: Dict[str, float] = {}
    for row, sp in zip(agent.table.itertuples(index=False), agent.specs):
        initial_by_cat[row.cat_id] = initial_by_cat.get(row.cat_id, 0.0) + float(sp.on_hand0)

    return {
        "agent_id": payload.get("agent_id"),
        "schema_version": payload.get("schema_version"),
        "generated_at_utc": payload.get("generated_at_utc"),
        "source": payload.get("source"),
        "assumptions": payload.get("assumptions"),
        "metrics": payload.get("metrics"),
        "category_signals": payload.get("category_signals", []),
        "stockout_signals": payload.get("stockout_signals", []),
        "initial_inventory_estimate": {
            "total_units": round(initial_total_stock, 2),
            "by_category": {k: round(v, 2) for k, v in initial_by_cat.items()},
            "note": (
                "Calculé selon les hypothèses natives de l'Agent 3 "
                "(INITIAL_COVERAGE_DAYS x demande moyenne journalière)."
            ),
        },
        "available_scenarios": [
            {"id": k, "label": v["label"], "kind": v["kind"]}
            for k, v in cfg3.SCENARIOS.items()
        ]
        + [{"id": "custom", "label": "Retard personnalisé (jours fixes)", "kind": "fixed"}],
        "limitations": payload.get("limitations", []),
    }


def _summarize_paths(
    paths_dict: Dict[str, np.ndarray],
    baseline_paths_dict: Dict[str, np.ndarray],
    dates: List[Any],
) -> List[Dict[str, Any]]:
    """Construit une courbe quotidienne (moyenne, P10, P50, P90) à partir des trajectoires SimPy."""
    if not paths_dict:
        return []
    # Agrégation des séries suivies (somme sur le sous-ensemble suivi pour chaque réplication)
    keys = [k for k in paths_dict.keys() if k in baseline_paths_dict]
    if not keys:
        return []
    scen_mat = sum(paths_dict[k] for k in keys)  # (n_runs, T)
    base_mat = sum(baseline_paths_dict[k] for k in keys)

    timeline = []
    for t_idx, dt in enumerate(dates):
        s_col = scen_mat[:, t_idx]
        b_col = base_mat[:, t_idx]
        timeline.append(
            {
                "day_index": t_idx + 1,
                "date": str(dt)[:10],
                "scenario_mean": round(float(np.mean(s_col)), 2),
                "scenario_p10": round(float(np.quantile(s_col, 0.10)), 2),
                "scenario_p50": round(float(np.quantile(s_col, 0.50)), 2),
                "scenario_p90": round(float(np.quantile(s_col, 0.90)), 2),
                "nominal_mean": round(float(np.mean(b_col)), 2),
                "nominal_p10": round(float(np.quantile(b_col, 0.10)), 2),
                "nominal_p90": round(float(np.quantile(b_col, 0.90)), 2),
            }
        )
    return timeline


def run_simulation(
    scenario: str = "ais",
    delay_days: Optional[float] = None,
    cat_id: Optional[str] = None,
    series_id: Optional[str] = None,
    demand_multiplier: float = 1.0,
    n_runs: int = 200,
    seed: Optional[int] = None,
    initial_stock_override: Optional[float] = None,
    initial_coverage_days_override: Optional[float] = None,
) -> Dict[str, Any]:
    """Exécute une simulation réelle via le moteur SimPy de l'Agent 3."""
    t0 = time.perf_counter()
    sim_id = str(uuid.uuid4())
    seed = cfg3.RANDOM_SEED if seed is None else int(seed)
    agent = get_base_agent()

    # Filtrage sur le sous-ensemble demandé tout en conservant series_index pour les graines CRN
    table = agent.table
    selected_indices: List[int] = []
    for idx, row in enumerate(table.itertuples(index=False)):
        if series_id and row.series_id != series_id:
            continue
        if cat_id and row.cat_id != cat_id:
            continue
        selected_indices.append(idx)

    if not selected_indices:
        raise ValueError("Aucune série ne correspond aux filtres sélectionnés.")

    sub_table = table.iloc[selected_indices].reset_index(drop=True)
    native_specs = [agent.specs[i] for i in selected_indices]

    has_override = (
        initial_stock_override is not None or initial_coverage_days_override is not None
    )
    assumptions_mode = "custom_override" if has_override else "native_agent3"

    if has_override:
        specs = []
        for sp in native_specs:
            if initial_stock_override is not None:
                # Si une seule série est simulée, on affecte la valeur ; sinon on répartit au prorata de mu_bar
                if len(native_specs) == 1:
                    new_on_hand = float(initial_stock_override)
                else:
                    total_mu = max(sum(x.mu_bar for x in native_specs), 1e-9)
                    new_on_hand = float(initial_stock_override) * (sp.mu_bar / total_mu)
            else:
                new_on_hand = max(0.0, float(initial_coverage_days_override) * sp.mu_bar)
            specs.append(
                replace(
                    sp,
                    on_hand0=new_on_hand,
                    pipeline_qty=float(max(sp.S - new_on_hand, 1.0)),
                )
            )
    else:
        specs = native_specs

    if delay_days is not None:
        scenario_spec = {
            "kind": "fixed",
            "delay_days": float(delay_days),
            "label": f"Retard fixe de {delay_days} jours",
        }
        scenario_name = "custom_fixed"
    else:
        scenario_name = scenario if scenario in cfg3.SCENARIOS else cfg3.DEFAULT_SCENARIO
        scenario_spec = cfg3.SCENARIOS[scenario_name]

    rng = np.random.default_rng(seed + 1)
    delays = agent.delay_model.sample(scenario_spec, n_runs, rng)

    # Enregistrer les trajectoires quotidiennes pour la série choisie ou le top 5 en demande
    if len(specs) <= 5:
        record_ids = tuple(sp.series_id for sp in specs)
    else:
        top_specs = sorted(specs, key=lambda s: s.mu_bar, reverse=True)[:5]
        record_ids = tuple(sp.series_id for sp in top_specs)

    baseline_res = run_monte_carlo(
        specs,
        np.zeros(n_runs),
        n_runs=n_runs,
        seed=seed,
        demand_multiplier=demand_multiplier,
        series_index=selected_indices,
        record_paths_for=record_ids,
    )
    scenario_res = run_monte_carlo(
        specs,
        delays,
        n_runs=n_runs,
        seed=seed,
        demand_multiplier=demand_multiplier,
        series_index=selected_indices,
        record_paths_for=record_ids,
    )

    signals_df = build_signal_table(
        scenario_res.summary, baseline_res.summary, sub_table, agent.dates
    )
    metrics = portfolio_metrics(signals_df, scenario_res)
    categories = category_summary(signals_df).to_dict(orient="records")
    stock_paths = _summarize_paths(scenario_res.paths, baseline_res.paths, agent.dates)

    # Garder top 100 séries les plus risquées dans la réponse pour la table UI
    series_rows = signals_df.drop(columns=["risk_rank"]).head(100).to_dict(orient="records")
    duration_ms = int((time.perf_counter() - t0) * 1000)

    payload = _clean(
        {
            "simulation_id": sim_id,
            "created_at": utc_now_iso(),
            "status": "completed",
            "duration_ms": duration_ms,
            "parameters": {
                "scenario": scenario_name,
                "scenario_label": scenario_spec.get("label"),
                "delay_days": delay_days,
                "cat_id": cat_id or "ALL",
                "series_id": series_id,
                "demand_multiplier": demand_multiplier,
                "n_runs": n_runs,
                "seed": seed,
                "initial_stock_override": initial_stock_override,
                "initial_coverage_days_override": initial_coverage_days_override,
                "assumptions_mode": assumptions_mode,
                "native_initial_stock_total": round(sum(sp.on_hand0 for sp in native_specs), 2),
                "simulated_initial_stock_total": round(sum(sp.on_hand0 for sp in specs), 2),
                "tracked_series_for_curve": list(record_ids),
            },
            "metrics": metrics,
            "category_signals": categories,
            "stock_paths": stock_paths,
            "series_results": series_rows,
            "total_series_simulated": len(specs),
        }
    )

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO simulations (
                id, created_at, scenario, delay_days, cat_id, series_id,
                demand_multiplier, n_runs, initial_stock_override,
                initial_coverage_days_override, assumptions_mode, status,
                duration_ms, metrics_json, category_signals_json,
                series_results_json, stock_paths_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sim_id,
                payload["created_at"],
                scenario_name,
                delay_days,
                cat_id or "ALL",
                series_id,
                demand_multiplier,
                n_runs,
                initial_stock_override,
                initial_coverage_days_override,
                assumptions_mode,
                "completed",
                duration_ms,
                json.dumps(payload["metrics"], ensure_ascii=False),
                json.dumps(payload["category_signals"], ensure_ascii=False),
                json.dumps(payload["series_results"], ensure_ascii=False),
                json.dumps(payload["stock_paths"], ensure_ascii=False),
            ),
        )

    log_agent_event(
        "agent3",
        "simulate",
        "success",
        f"Simulation SimPy ({scenario_name}, {len(specs)} séries x {n_runs} runs) terminée.",
        duration_ms=duration_ms,
        details={"simulation_id": sim_id, "assumptions_mode": assumptions_mode},
    )
    return payload


def get_simulation_by_id(sim_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM simulations WHERE id = ?", (sim_id,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    return {
        "simulation_id": d["id"],
        "created_at": d["created_at"],
        "status": d["status"],
        "duration_ms": d["duration_ms"],
        "parameters": {
            "scenario": d["scenario"],
            "delay_days": d["delay_days"],
            "cat_id": d["cat_id"],
            "series_id": d["series_id"],
            "demand_multiplier": d["demand_multiplier"],
            "n_runs": d["n_runs"],
            "initial_stock_override": d["initial_stock_override"],
            "initial_coverage_days_override": d["initial_coverage_days_override"],
            "assumptions_mode": d["assumptions_mode"],
        },
        "metrics": json.loads(d["metrics_json"]) if d["metrics_json"] else {},
        "category_signals": json.loads(d["category_signals_json"]) if d["category_signals_json"] else [],
        "series_results": json.loads(d["series_results_json"]) if d["series_results_json"] else [],
        "stock_paths": json.loads(d["stock_paths_json"]) if d["stock_paths_json"] else [],
        "error": d["error"],
    }


def list_simulation_history(limit: int = 20) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, created_at, scenario, delay_days, cat_id, series_id, n_runs, assumptions_mode, status, duration_ms, metrics_json FROM simulations ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        metrics = json.loads(d["metrics_json"]) if d["metrics_json"] else {}
        out.append(
            {
                "simulation_id": d["id"],
                "created_at": d["created_at"],
                "scenario": d["scenario"],
                "delay_days": d["delay_days"],
                "cat_id": d["cat_id"],
                "series_id": d["series_id"],
                "n_runs": d["n_runs"],
                "assumptions_mode": d["assumptions_mode"],
                "status": d["status"],
                "duration_ms": d["duration_ms"],
                "portfolio_fill_rate": metrics.get("portfolio_fill_rate"),
                "expected_lost_units": metrics.get("expected_lost_units"),
                "n_series": metrics.get("n_series"),
            }
        )
    return out


def get_agent3_status() -> Dict[str, Any]:
    sig_exists = cfg3.AGENT3_SIGNALS_FILE.exists()
    a1_exists = cfg3.AGENT1_SIGNALS_FILE.exists()
    a2_exists = cfg3.AGENT2_FORECASTS_JSON.exists()
    prices_exists = cfg3.SERIES_PRICES_FILE.exists() or cfg3.M5_SELL_PRICES_FILE.exists()
    can_run = a1_exists and a2_exists and prices_exists
    if sig_exists:
        payload = load_agent3_baseline_payload()
        return {
            "agent_id": "agent3",
            "name": "Stock Simulator",
            "french_name": "Agent 3 — Simulateur-Rupture (SimPy)",
            "status": "ready" if can_run else "degraded",
            "output_available": True,
            "can_run": can_run,
            "last_run": payload.get("generated_at_utc"),
            "metrics": payload.get("metrics"),
            "missing_files": [],
        }
    return {
        "agent_id": "agent3",
        "name": "Stock Simulator",
        "french_name": "Agent 3 — Simulateur-Rupture (SimPy)",
        "status": "ready" if can_run else "blocked",
        "output_available": False,
        "can_run": can_run,
        "last_run": None,
        "metrics": None,
        "missing_files": [str(cfg3.AGENT3_SIGNALS_FILE.relative_to(Config.PROJECT_ROOT))],
    }

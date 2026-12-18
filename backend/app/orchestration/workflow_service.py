"""Service d'orchestration multi-agents réutilisant le graphe LangGraph existant."""

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.config import Config
from backend.app.database.db import get_connection, log_agent_event, utc_now_iso
from backend.app.integrations.agent3_adapter import get_base_agent, load_agent3_baseline_payload
from backend.app.orchestration.locks import AGENT_RUN_LOCK
from src.orchestrator import PIPELINE_DIR
from src.orchestrator.graph import build_graph


def _update_workflow_row(run_id: str, **fields: Any) -> None:
    cols = []
    vals = []
    for k, v in fields.items():
        cols.append(f"{k} = ?")
        vals.append(v)
    cols.append("updated_at = ?")
    vals.append(utc_now_iso())
    vals.append(run_id)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE workflow_runs SET {', '.join(cols)} WHERE id = ?",
            tuple(vals),
        )


def _execute_langgraph_job(run_id: str, params: Dict[str, Any]) -> None:
    """Exécute le workflow en série : les analyses concurrentes attendent leur tour (statut « pending »)."""
    with AGENT_RUN_LOCK:
        _run_job(run_id, params)


def _run_job(run_id: str, params: Dict[str, Any]) -> None:
    t0 = time.perf_counter()
    steps: Dict[str, Dict[str, Any]] = {
        "agent1": {"label": "Agent 1 — Signaux Maritimes", "status": "running", "summary": None},
        "agent2": {"label": "Agent 2 — Prévisions Demande", "status": "running", "summary": None},
        "agent3": {"label": "Agent 3 — Simulateur SimPy", "status": "pending", "summary": None},
        "agent4": {"label": "Agent 4 — Optimiseur Contingence", "status": "pending", "summary": None},
        "report": {"label": "Rapport Final", "status": "pending", "summary": None},
    }
    _update_workflow_row(
        run_id,
        status="running",
        steps_json=json.dumps(steps, ensure_ascii=False),
    )

    try:
        graph = build_graph()
        state: Dict[str, Any] = {
            "scenario": params["scenario"],
            "delay_days": params["delay_days"],
            "demand_multiplier": params["demand_multiplier"],
            "n_runs": params["n_runs"],
            "run_upstream": params["run_upstream"],
            "write": params["write"],
            "log": [],
            "agent3_obj": get_base_agent(),     # Agent 3 déjà initialisé (évite de recharger les contrats)
        }
        if params.get("service_target") is not None:
            state["service_target"] = params["service_target"]

        accumulated_logs: List[str] = []
        final_state: Dict[str, Any] = dict(state)

        for chunk in graph.stream(state, stream_mode="updates"):
            for node_name, node_out in chunk.items():
                if not isinstance(node_out, dict):
                    continue
                for k, v in node_out.items():
                    if k == "log" and isinstance(v, list):
                        accumulated_logs.extend(v)
                    else:
                        final_state[k] = v

                if node_name == "agent1":
                    steps["agent1"]["status"] = "completed"
                    steps["agent1"]["summary"] = node_out.get("agent1")
                elif node_name == "agent2":
                    steps["agent2"]["status"] = "completed"
                    steps["agent2"]["summary"] = node_out.get("agent2")
                elif node_name == "agent3":
                    steps["agent3"]["status"] = "completed"
                    a3_metrics = (node_out.get("agent3") or {}).get("metrics")
                    steps["agent3"]["summary"] = a3_metrics
                    # Déterminer si agent4 va être exécuté ou ignoré
                    steps["agent4"]["status"] = "running"
                elif node_name == "agent4":
                    steps["agent4"]["status"] = "completed"
                    steps["agent4"]["summary"] = (node_out.get("agent4") or {}).get("summary")
                elif node_name == "report":
                    if steps["agent4"]["status"] != "completed":
                        steps["agent4"]["status"] = "skipped"
                    steps["report"]["status"] = "completed"

                _update_workflow_row(
                    run_id,
                    steps_json=json.dumps(steps, ensure_ascii=False),
                    logs_json=json.dumps(accumulated_logs, ensure_ascii=False),
                )

        a3_out = final_state.get("agent3") or {}
        a4_out = final_state.get("agent4") or {}
        summary = {
            "agent1": final_state.get("agent1"),
            "agent2": final_state.get("agent2"),
            "agent3_metrics": a3_out.get("metrics"),
            "agent3_top_risks": (a3_out.get("stockout_signals") or [])[:15],
            "agent4_summary": a4_out.get("summary") if a4_out else None,
            "agent4_strategy_comparison": a4_out.get("strategy_comparison") if a4_out else [],
            "agent4_top_recommendations": (a4_out.get("recommendations") or [])[:15] if a4_out else [],
        }

        if params.get("write"):
            PIPELINE_DIR.mkdir(parents=True, exist_ok=True)
            (PIPELINE_DIR / "rapport_final.md").write_text(
                final_state.get("report", ""), encoding="utf-8"
            )
            (PIPELINE_DIR / "pipeline_summary.json").write_text(
                json.dumps(
                    {
                        "log": accumulated_logs,
                        "agent3_metrics": a3_out.get("metrics"),
                        "agent4_summary": a4_out.get("summary") if a4_out else None,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        dur = int((time.perf_counter() - t0) * 1000)
        _update_workflow_row(
            run_id,
            status="completed",
            steps_json=json.dumps(steps, ensure_ascii=False),
            logs_json=json.dumps(accumulated_logs, ensure_ascii=False),
            result_summary_json=json.dumps(summary, ensure_ascii=False),
            report_md=final_state.get("report", ""),
            duration_ms=dur,
        )
        log_agent_event(
            "orchestrator",
            "workflow_run",
            "success",
            f"Workflow LangGraph ({params['scenario']}) terminé en {dur} ms.",
            duration_ms=dur,
            details={"run_id": run_id},
        )
    except Exception as exc:
        dur = int((time.perf_counter() - t0) * 1000)
        for s in steps.values():
            if s["status"] == "running":
                s["status"] = "failed"
        _update_workflow_row(
            run_id,
            status="failed",
            steps_json=json.dumps(steps, ensure_ascii=False),
            error=str(exc),
            duration_ms=dur,
        )
        log_agent_event(
            "orchestrator",
            "workflow_run",
            "error",
            f"Échec du workflow LangGraph : {exc}",
            duration_ms=dur,
            details={"run_id": run_id},
        )


def start_workflow(params: Dict[str, Any]) -> Dict[str, Any]:
    """Lance le graphe LangGraph en arrière-plan et retourne immédiatement le run_id."""
    run_id = str(uuid.uuid4())
    now = utc_now_iso()
    init_steps = {
        "agent1": {"label": "Agent 1 — Signaux Maritimes", "status": "pending", "summary": None},
        "agent2": {"label": "Agent 2 — Prévisions Demande", "status": "pending", "summary": None},
        "agent3": {"label": "Agent 3 — Simulateur SimPy", "status": "pending", "summary": None},
        "agent4": {"label": "Agent 4 — Optimiseur Contingence", "status": "pending", "summary": None},
        "report": {"label": "Rapport Final", "status": "pending", "summary": None},
    }
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO workflow_runs (id, created_at, updated_at, status, params_json, steps_json, logs_json)
            VALUES (?, ?, ?, 'pending', ?, ?, '[]')
            """,
            (
                run_id,
                now,
                now,
                json.dumps(params, ensure_ascii=False),
                json.dumps(init_steps, ensure_ascii=False),
            ),
        )

    thread = threading.Thread(
        target=_execute_langgraph_job,
        args=(run_id, params),
        daemon=True,
        name=f"langgraph-{run_id[:8]}",
    )
    thread.start()

    return {
        "run_id": run_id,
        "status": "pending",
        "created_at": now,
        "params": params,
    }


def _row_to_workflow(row) -> Dict[str, Any]:
    d = dict(row)
    return {
        "run_id": d["id"],
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
        "status": d["status"],
        "params": json.loads(d["params_json"]) if d.get("params_json") else {},
        "steps": json.loads(d["steps_json"]) if d.get("steps_json") else {},
        "logs": json.loads(d["logs_json"]) if d.get("logs_json") else [],
        "result_summary": json.loads(d["result_summary_json"]) if d.get("result_summary_json") else None,
        "report_md": d.get("report_md"),
        "duration_ms": d.get("duration_ms"),
        "error": d.get("error"),
    }


def get_workflow_status(run_id: str) -> Optional[Dict[str, Any]]:
    if run_id == "baseline_output":
        return get_baseline_pipeline_run()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM workflow_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        return None
    return _row_to_workflow(row)


def _baseline_params(summary_file: Path) -> Dict[str, Any]:
    """Paramètres réels de la sortie de référence (lus dans le contrat de l'Agent 3)."""
    params: Dict[str, Any] = {"source": str(summary_file.relative_to(Config.PROJECT_ROOT))}
    try:
        src = load_agent3_baseline_payload()["source"]
        params["scenario"] = src["scenario"].get("name")
        params["n_runs"] = src["run"].get("n_runs")
    except (FileNotFoundError, KeyError):
        pass
    return params


def get_baseline_pipeline_run() -> Optional[Dict[str, Any]]:
    """Lit la trace de référence existante dans outputs/agent3/pipeline/ ou outputs/pipeline/."""
    candidates = [
        PIPELINE_DIR,
        Config.OUTPUTS_DIR / "agent3" / "pipeline",
    ]
    for folder in candidates:
        summary_file = folder / "pipeline_summary.json"
        if summary_file.exists():
            data = json.loads(summary_file.read_text(encoding="utf-8"))
            report_file = folder / "rapport_final.md"
            report_md = report_file.read_text(encoding="utf-8") if report_file.exists() else ""
            return {
                "run_id": "baseline_output",
                "created_at": "Référence pré-calculée",
                "updated_at": "Référence pré-calculée",
                "status": "completed",
                "params": _baseline_params(summary_file),
                "steps": {
                    "agent1": {"label": "Agent 1 — Signaux Maritimes", "status": "completed"},
                    "agent2": {"label": "Agent 2 — Prévisions Demande", "status": "completed"},
                    "agent3": {"label": "Agent 3 — Simulateur SimPy", "status": "completed"},
                    "agent4": {"label": "Agent 4 — Optimiseur Contingence", "status": "completed"},
                    "report": {"label": "Rapport Final", "status": "completed"},
                },
                "logs": data.get("log", []),
                "result_summary": {
                    "agent3_metrics": data.get("agent3_metrics"),
                    "agent4_summary": data.get("agent4_summary"),
                },
                "report_md": report_md,
                "duration_ms": None,
                "error": None,
            }
    return None


def list_workflow_history(limit: int = 20) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM workflow_runs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    items = [_row_to_workflow(r) for r in rows]
    baseline = get_baseline_pipeline_run()
    if baseline:
        items.append(baseline)
    return items


def get_langgraph_mermaid() -> str:
    """Retourne la définition Mermaid réelle du graphe LangGraph existant."""
    graph = build_graph()
    return graph.get_graph().draw_mermaid()

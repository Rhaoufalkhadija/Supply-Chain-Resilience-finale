"""Couche d'accès SQLite (architecture prête pour migration PostgreSQL)."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.config import Config


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db_path() -> Path:
    db_path = Config.get_sqlite_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


@contextmanager
def get_connection():
    """Fournit une connexion SQLite avec row_factory=sqlite3.Row."""
    conn = sqlite3.connect(str(get_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Initialise les tables SQLite si elles n'existent pas."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS simulations (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                scenario TEXT NOT NULL,
                delay_days REAL,
                cat_id TEXT,
                series_id TEXT,
                demand_multiplier REAL NOT NULL DEFAULT 1.0,
                n_runs INTEGER NOT NULL DEFAULT 200,
                initial_stock_override REAL,
                initial_coverage_days_override REAL,
                assumptions_mode TEXT NOT NULL DEFAULT 'native_agent3',
                status TEXT NOT NULL DEFAULT 'completed',
                duration_ms INTEGER,
                metrics_json TEXT,
                category_signals_json TEXT,
                series_results_json TEXT,
                stock_paths_json TEXT,
                error TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS strategy_validations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                series_id TEXT NOT NULL,
                option_id TEXT NOT NULL,
                option_label TEXT,
                family TEXT,
                fill_rate_before REAL,
                fill_rate_after REAL,
                gain REAL,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'validated',
                workflow_run_id TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS workflow_runs (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                status TEXT NOT NULL,
                params_json TEXT,
                steps_json TEXT,
                logs_json TEXT,
                result_summary_json TEXT,
                report_md TEXT,
                duration_ms INTEGER,
                error TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                duration_ms INTEGER,
                message TEXT NOT NULL,
                details_json TEXT
            )
            """
        )


def log_agent_event(
    agent_id: str,
    action: str,
    status: str,
    message: str,
    duration_ms: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Enregistre un événement d'exécution ou d'erreur d'agent."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO agent_logs (timestamp, agent_id, action, status, duration_ms, message, details_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                utc_now_iso(),
                agent_id,
                action,
                status,
                duration_ms,
                message,
                json.dumps(details, ensure_ascii=False) if details is not None else None,
            ),
        )


def get_recent_agent_logs(limit: int = 100, agent_id: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        if agent_id:
            rows = conn.execute(
                "SELECT * FROM agent_logs WHERE agent_id = ? ORDER BY id DESC LIMIT ?",
                (agent_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM agent_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        if item.get("details_json"):
            try:
                item["details"] = json.loads(item["details_json"])
            except json.JSONDecodeError:
                item["details"] = None
        else:
            item["details"] = None
        item.pop("details_json", None)
        result.append(item)
    return result

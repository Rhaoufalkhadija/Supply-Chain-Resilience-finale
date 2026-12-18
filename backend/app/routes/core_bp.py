"""Routes Risk Management, Recommendations, AI Agents & Data Sources."""

from flask import Blueprint, jsonify, request

from backend.app.database.db import get_recent_agent_logs
from backend.app.integrations.agent1_adapter import execute_agent1_upstream, get_agent1_status
from backend.app.integrations.agent2_adapter import execute_agent2_check, get_agent2_status
from backend.app.integrations.agent3_adapter import get_agent3_status, run_simulation
from backend.app.integrations.agent4_adapter import (
    get_agent4_status,
    get_recommendations,
    run_agent4_optimizer,
    simulate_strategy,
    validate_strategy,
)
from backend.app.orchestration.workflow_service import (
    get_langgraph_mermaid,
    get_workflow_status,
    list_workflow_history,
    start_workflow,
)
from backend.app.schemas.validators import (
    ValidationError,
    parse_optional_float,
    parse_positive_int,
    validate_workflow_payload,
)
from backend.app.services.data_sources_service import get_data_sources_audit
from backend.app.services.risk_service import get_risks_overview

core_bp = Blueprint("core", __name__)


@core_bp.route("/risks", methods=["GET"])
def risks():
    page = parse_positive_int(request.args.get("page"), "page", 1, 1, 1000)
    page_size = parse_positive_int(request.args.get("page_size"), "page_size", 50, 1, 200)
    return jsonify(
        get_risks_overview(
            severity=request.args.get("severity"),
            category=request.args.get("category"),
            agent_source=request.args.get("agent_id"),
            search=request.args.get("search"),
            page=page,
            page_size=page_size,
        )
    )


@core_bp.route("/recommendations", methods=["GET"])
def recommendations():
    page = parse_positive_int(request.args.get("page"), "page", 1, 1, 1000)
    page_size = parse_positive_int(request.args.get("page_size"), "page_size", 50, 1, 500)
    action_only = request.args.get("action_only", "false").lower() == "true"
    return jsonify(
        get_recommendations(
            family=request.args.get("family"),
            category=request.args.get("category"),
            action_only=action_only,
            search=request.args.get("search"),
            page=page,
            page_size=page_size,
        )
    )


@core_bp.route("/recommendations/simulate", methods=["POST"])
def recommendations_simulate():
    data = request.get_json(silent=True) or {}
    option_id = data.get("option_id")
    if not option_id:
        raise ValidationError("Le paramètre 'option_id' est requis.")
    series_id = data.get("series_id") or None
    cat_id = data.get("cat_id") or None
    if cat_id == "ALL":
        cat_id = None
    scenario = str(data.get("scenario", "ais"))
    delay_days = parse_optional_float(data.get("delay_days"), "delay_days", min_val=0.0, max_val=90.0)
    n_runs = parse_positive_int(data.get("n_runs"), "n_runs", 100, 20, 300)
    return jsonify(
        simulate_strategy(
            option_id=option_id,
            series_id=series_id,
            cat_id=cat_id,
            scenario=scenario,
            delay_days=delay_days,
            n_runs=n_runs,
        )
    )


@core_bp.route("/recommendations/<path:series_id>/validate", methods=["POST"])
def recommendations_validate(series_id: str):
    data = request.get_json(silent=True) or {}
    res = validate_strategy(
        series_id=series_id,
        option_id=data.get("option_id"),
        notes=str(data.get("notes", "")),
        workflow_run_id=data.get("workflow_run_id"),
    )
    return jsonify(res), 201


@core_bp.route("/workflow/run", methods=["POST"])
def workflow_run():
    data = request.get_json(silent=True) or {}
    params = validate_workflow_payload(data)
    res = start_workflow(params)
    return jsonify(res), 202


@core_bp.route("/workflow/<run_id>/status", methods=["GET"])
def workflow_status(run_id: str):
    item = get_workflow_status(run_id)
    if item is None:
        return jsonify({"error": f"Workflow introuvable : {run_id}"}), 404
    return jsonify(item)


@core_bp.route("/workflow/history", methods=["GET"])
def workflow_history():
    limit = parse_positive_int(request.args.get("limit"), "limit", 20, 1, 100)
    return jsonify({"items": list_workflow_history(limit=limit)})


@core_bp.route("/workflow/graph", methods=["GET"])
def workflow_graph():
    return jsonify({"mermaid": get_langgraph_mermaid()})


@core_bp.route("/agents/status", methods=["GET"])
def agents_status():
    return jsonify(
        {
            "agents": [
                get_agent1_status(),
                get_agent2_status(),
                get_agent3_status(),
                get_agent4_status(),
            ]
        }
    )


@core_bp.route("/agents/logs", methods=["GET"])
def agents_logs():
    limit = parse_positive_int(request.args.get("limit"), "limit", 100, 1, 500)
    agent_id = request.args.get("agent_id")
    return jsonify({"items": get_recent_agent_logs(limit=limit, agent_id=agent_id)})


@core_bp.route("/agents/<agent_id>/run", methods=["POST"])
def agents_run(agent_id: str):
    if agent_id == "agent1":
        return jsonify(execute_agent1_upstream())
    if agent_id == "agent2":
        return jsonify(execute_agent2_check())
    if agent_id == "agent3":
        return jsonify(run_simulation(scenario="ais", n_runs=100))
    if agent_id == "agent4":
        return jsonify(run_agent4_optimizer(n_runs=50))
    return jsonify({"error": f"Agent inconnu : {agent_id}"}), 404


@core_bp.route("/data-sources", methods=["GET"])
def data_sources():
    return jsonify(get_data_sources_audit())

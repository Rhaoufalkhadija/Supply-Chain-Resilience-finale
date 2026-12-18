"""Routes Inventory & Simulation (Agent 3 SimPy)."""

from flask import Blueprint, jsonify, request

from backend.app.integrations.agent3_adapter import (
    get_inventory_summary,
    get_simulation_by_id,
    list_simulation_history,
    run_simulation,
)
from backend.app.schemas.validators import parse_positive_int, validate_simulation_payload

simulation_bp = Blueprint("simulation", __name__)


@simulation_bp.route("/inventory/summary", methods=["GET"])
def inventory_summary():
    return jsonify(get_inventory_summary())


@simulation_bp.route("/simulation/run", methods=["POST"])
def simulation_run():
    raw = request.get_json(silent=True)
    params = validate_simulation_payload(raw or {})
    result = run_simulation(**params)
    return jsonify(result), 201


@simulation_bp.route("/simulation/history", methods=["GET"])
def simulation_history():
    limit = parse_positive_int(request.args.get("limit"), "limit", 20, 1, 100)
    return jsonify({"items": list_simulation_history(limit=limit)})


@simulation_bp.route("/simulation/<simulation_id>", methods=["GET"])
def simulation_detail(simulation_id: str):
    sim = get_simulation_by_id(simulation_id)
    if sim is None:
        return jsonify({"error": f"Simulation introuvable : {simulation_id}"}), 404
    return jsonify(sim)

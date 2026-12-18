"""Routes Maritime Monitoring (Agent 1)."""

from flask import Blueprint, jsonify, request

from backend.app.integrations.agent1_adapter import (
    get_anomalies,
    get_congestion_series,
    get_map_points,
    get_maritime_summary,
    get_waiting_signals,
)
from backend.app.schemas.validators import parse_positive_int

maritime_bp = Blueprint("maritime", __name__)


@maritime_bp.route("/maritime/summary", methods=["GET"])
def maritime_summary():
    return jsonify(get_maritime_summary())


@maritime_bp.route("/maritime/signals", methods=["GET"])
def maritime_signals():
    page = parse_positive_int(request.args.get("page"), "page", 1, 1, 10000)
    page_size = parse_positive_int(request.args.get("page_size"), "page_size", 50, 1, 200)
    return jsonify(
        get_waiting_signals(
            category=request.args.get("category"),
            confidence=request.args.get("confidence"),
            risk_level=request.args.get("risk_level"),
            date_from=request.args.get("date_from"),
            date_to=request.args.get("date_to"),
            search=request.args.get("search"),
            page=page,
            page_size=page_size,
        )
    )


@maritime_bp.route("/maritime/anomalies", methods=["GET"])
def maritime_anomalies():
    page = parse_positive_int(request.args.get("page"), "page", 1, 1, 10000)
    page_size = parse_positive_int(request.args.get("page_size"), "page_size", 50, 1, 200)
    return jsonify(
        get_anomalies(
            method=request.args.get("method"),
            nav_status=request.args.get("nav_status"),
            date_from=request.args.get("date_from"),
            date_to=request.args.get("date_to"),
            search=request.args.get("search"),
            page=page,
            page_size=page_size,
        )
    )


@maritime_bp.route("/maritime/congestion", methods=["GET"])
def maritime_congestion():
    high_only = request.args.get("high_activity_only", "false").lower() == "true"
    return jsonify(
        get_congestion_series(
            date_from=request.args.get("date_from"),
            date_to=request.args.get("date_to"),
            high_activity_only=high_only,
        )
    )


@maritime_bp.route("/maritime/map", methods=["GET"])
def maritime_map():
    kind = request.args.get("kind", "all")
    category = request.args.get("category")
    limit = parse_positive_int(request.args.get("limit"), "limit", 350, 10, 1000)
    return jsonify(get_map_points(kind=kind, category=category, limit=limit))

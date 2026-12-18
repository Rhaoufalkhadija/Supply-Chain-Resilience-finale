"""Routes Dashboard et santé système."""

from flask import Blueprint, jsonify

from backend.app.config import Config
from backend.app.database.db import utc_now_iso
from backend.app.services.dashboard_service import get_dashboard_summary

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/health", methods=["GET"])
def health():
    return jsonify(
        {
            "status": "ok",
            "service": "SupplyChain Intelligence API",
            "timestamp_utc": utc_now_iso(),
            "gemini_configured": bool(Config.GEMINI_API_KEY),
        }
    )


@dashboard_bp.route("/dashboard/summary", methods=["GET"])
def dashboard_summary():
    return jsonify(get_dashboard_summary())

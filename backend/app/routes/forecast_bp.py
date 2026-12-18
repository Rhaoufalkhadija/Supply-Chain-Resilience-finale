"""Routes Demand Forecasting (Agent 2)."""

from flask import Blueprint, jsonify, request

from backend.app.integrations.agent2_adapter import (
    get_forecast_overview,
    get_product_forecast,
    list_forecast_products,
)
from backend.app.schemas.validators import parse_positive_int

forecast_bp = Blueprint("forecast", __name__)


@forecast_bp.route("/forecast/overview", methods=["GET"])
def forecast_overview():
    return jsonify(get_forecast_overview())


@forecast_bp.route("/forecast/products", methods=["GET"])
def forecast_products():
    page = parse_positive_int(request.args.get("page"), "page", 1, 1, 1000)
    page_size = parse_positive_int(request.args.get("page_size"), "page_size", 50, 1, 600)
    return jsonify(
        list_forecast_products(
            category=request.args.get("category"),
            store=request.args.get("store"),
            state=request.args.get("state"),
            search=request.args.get("search"),
            page=page,
            page_size=page_size,
        )
    )


@forecast_bp.route("/forecast/<path:series_id>", methods=["GET"])
def forecast_detail(series_id: str):
    horizon = parse_positive_int(request.args.get("horizon"), "horizon", 28, 1, 28)
    return jsonify(get_product_forecast(series_id, horizon=horizon))

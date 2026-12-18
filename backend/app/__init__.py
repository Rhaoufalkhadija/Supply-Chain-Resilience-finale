"""Factory Flask pour SupplyChain Intelligence."""

import logging
import sys
from pathlib import Path

from flask import Flask, abort, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException
from flask_cors import CORS

# S'assurer que la racine du projet est dans sys.path pour importer src.*
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import Config
from backend.app.database.db import init_db
from backend.app.integrations.agent1_adapter import MissingAgentDataError
from backend.app.routes.core_bp import core_bp
from backend.app.routes.dashboard_bp import dashboard_bp
from backend.app.routes.forecast_bp import forecast_bp
from backend.app.routes.maritime_bp import maritime_bp
from backend.app.routes.simulation_bp import simulation_bp
from backend.app.schemas.validators import ValidationError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    if test_config:
        app.config.update(test_config)

    CORS(app, resources={r"/api/*": {"origins": Config.CORS_ORIGINS}})
    init_db()

    app.register_blueprint(dashboard_bp, url_prefix="/api")
    app.register_blueprint(maritime_bp, url_prefix="/api")
    app.register_blueprint(forecast_bp, url_prefix="/api")
    app.register_blueprint(simulation_bp, url_prefix="/api")
    app.register_blueprint(core_bp, url_prefix="/api")

    @app.errorhandler(ValidationError)
    def handle_validation_error(exc: ValidationError):
        return jsonify({"error": str(exc), "code": "VALIDATION_ERROR"}), 400

    @app.errorhandler(MissingAgentDataError)
    def handle_missing_agent_data(exc: MissingAgentDataError):
        return (
            jsonify(
                {
                    "error": str(exc),
                    "code": "MISSING_AGENT_DATA",
                    "missing_files": exc.missing_files,
                }
            ),
            424,
        )

    @app.errorhandler(FileNotFoundError)
    def handle_file_not_found(exc: FileNotFoundError):
        return jsonify({"error": str(exc), "code": "FILE_NOT_FOUND"}), 424

    @app.errorhandler(KeyError)
    def handle_key_error(exc: KeyError):
        return jsonify({"error": str(exc).strip("'"), "code": "NOT_FOUND"}), 404

    @app.errorhandler(ValueError)
    def handle_value_error(exc: ValueError):
        return jsonify({"error": str(exc), "code": "BAD_REQUEST"}), 400

    @app.errorhandler(HTTPException)
    def handle_http_error(exc: HTTPException):
        """404, 405... restent des erreurs HTTP normales (et non des erreurs 500)."""
        return jsonify({"error": exc.description, "code": exc.name.upper().replace(" ", "_")}), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        logging.exception("Erreur serveur inattendue")
        return jsonify({"error": f"Erreur interne : {exc}", "code": "INTERNAL_ERROR"}), 500

    # Préchauffage en arrière-plan : le premier affichage du tableau de bord est alors immédiat
    if not app.config.get("TESTING") and not app.config.get("DISABLE_WARMUP"):
        import threading

        def _warm_up() -> None:
            try:
                from backend.app.integrations.agent3_adapter import get_portfolio_stock_curve

                get_portfolio_stock_curve()
            except Exception:  # noqa: BLE001 - le préchauffage ne doit jamais bloquer le serveur
                logging.getLogger(__name__).warning("Préchauffage de la courbe de stock impossible", exc_info=True)

        threading.Thread(target=_warm_up, daemon=True, name="warmup").start()

    # Frontend React construit (npm run build) : servi directement par Flask, sans Node
    dist = Config.PROJECT_ROOT / "frontend" / "dist"

    @app.route("/", defaults={"path": ""}, methods=["GET"])
    @app.route("/<path:path>", methods=["GET"])
    def serve_frontend(path: str):
        if path.startswith("api/") or path == "api":
            abort(404)
        if not (dist / "index.html").exists():
            return (
                "Frontend non construit. Lancez : cd frontend && npm install && npm run build "
                "(ou utilisez start.bat pour le mode développement).",
                200,
            )
        target = dist / path
        if path and target.is_file():
            return send_from_directory(dist, path)
        return send_from_directory(dist, "index.html")

    return app

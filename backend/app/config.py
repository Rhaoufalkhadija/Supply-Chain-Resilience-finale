"""Configuration centrale du backend Flask."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _resolve_path(env_key: str, default_rel: str) -> Path:
    raw = os.getenv(env_key, "").strip()
    if raw:
        p = Path(raw)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()
    return (PROJECT_ROOT / default_rel).resolve()


class Config:
    """Paramètres applicatifs chargés depuis les variables d'environnement."""

    PROJECT_ROOT = PROJECT_ROOT
    SRC_DIR = PROJECT_ROOT / "src"
    NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
    OUTPUTS_DIR = _resolve_path("OUTPUTS_DIR", "outputs")
    DATA_DIR = _resolve_path("DATA_DIR", "data")
    MODELS_DIR = _resolve_path("MODELS_DIR", "models")

    # SQLite par défaut (évolutif vers PostgreSQL via DATABASE_URL)
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(PROJECT_ROOT / 'backend' / 'app' / 'database' / 'supply_chain.db').as_posix()}",
    )

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-supply-chain-secret-key")
    FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
    FLASK_DEBUG = os.getenv("FLASK_ENV", "production").lower() == "development"   # débogueur actif uniquement en mode « development »

    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if o.strip()
    ]

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    @classmethod
    def get_sqlite_path(cls) -> Path:
        """Extrait le chemin SQLite à partir de DATABASE_URL."""
        url = cls.DATABASE_URL
        if url.startswith("sqlite:///"):
            raw = url[len("sqlite:///"):]
            p = Path(raw)
            return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()
        return (PROJECT_ROOT / "backend" / "app" / "database" / "supply_chain.db").resolve()

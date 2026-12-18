"""Service d'audit des sources de données et des fichiers requis (Page 8)."""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.config import Config


def _count_csv_rows(path: Path) -> Optional[int]:
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            return max(sum(1 for _ in f) - 1, 0)
    except OSError:
        return None


def _file_info(
    rel_path: str,
    role: str,
    dependent_agent: str,
    required_for_ui: bool,
    count_rows: bool = False,
    add_instructions: str = "",
) -> Dict[str, Any]:
    full_path = Config.PROJECT_ROOT / rel_path
    exists = full_path.is_file()
    size_bytes = full_path.stat().st_size if exists else None
    mtime = (
        datetime.fromtimestamp(full_path.stat().st_mtime, tz=timezone.utc).isoformat()
        if exists
        else None
    )
    records = None
    if exists and count_rows:
        if full_path.suffix == ".csv":
            records = _count_csv_rows(full_path)
        elif full_path.suffix == ".json":
            try:
                data = json.loads(full_path.read_text(encoding="utf-8"))
                if "waiting_signals" in data:
                    records = len(data["waiting_signals"])
                elif "series_forecasts" in data:
                    records = len(data["series_forecasts"])
                elif "stockout_signals" in data:
                    records = len(data["stockout_signals"])
                elif "recommendations" in data:
                    records = len(data["recommendations"])
            except Exception:
                records = None

    return {
        "name": full_path.name,
        "path": rel_path.replace("\\", "/"),
        "available": exists,
        "status": "Disponible" if exists else "Manquant",
        "size_mb": round(size_bytes / (1024 * 1024), 2) if size_bytes is not None else None,
        "last_updated_utc": mtime,
        "record_count": records,
        "role": role,
        "dependent_agent": dependent_agent,
        "required_for_ui": required_for_ui,
        "add_instructions": add_instructions,
    }


def get_data_sources_audit() -> Dict[str, Any]:
    ais_files = [
        _file_info(
            "data/ais/1499365.csv",
            "Dataset AIS brut MarineCadastre / NOAA",
            "Agent 1 (notebooks 01-02)",
            False,
            False,
            "Copier le fichier brut 1499365.csv dans data/ais/",
        ),
        _file_info(
            "outputs/agent1/cleaned_ais.csv",
            "Données AIS nettoyées (intermédiaire pour réexécution Agent 1)",
            "Agent 1 (run_agent1)",
            False,
            False,
            "Générer via notebooks/agent1_01_exploration_nettoyage_ais.ipynb ou copier dans outputs/agent1/",
        ),
        _file_info(
            "outputs/agent1/waiting_sequences.csv",
            "Séquences d'attente détectées",
            "Agent 1",
            True,
            True,
        ),
        _file_info(
            "outputs/agent1/anomalies.csv",
            "Anomalies de navigation (Isolation Forest & règles)",
            "Agent 1",
            True,
            True,
        ),
        _file_info(
            "outputs/agent1/congestion_hourly.csv",
            "Indicateurs horaires de congestion portuaire",
            "Agent 1",
            True,
            True,
        ),
        _file_info(
            "outputs/agent1/maritime_risk_indicators.csv",
            "Indicateurs agrégés de risque maritime",
            "Agent 1",
            True,
            True,
        ),
        _file_info(
            "outputs/agent1/agent1_signals.json",
            "Contrat JSON principal de l'Agent 1",
            "Agent 1 & Agent 3",
            True,
            True,
        ),
    ]

    m5_files = [
        _file_info(
            "data/m5/sales_train_evaluation.csv",
            "Historique des ventes M5 Forecasting",
            "Agent 2 (notebooks)",
            False,
            False,
            "Télécharger le dataset M5 et copier sales_train_evaluation.csv dans data/m5/",
        ),
        _file_info(
            "data/m5/calendar.csv",
            "Calendrier et événements M5",
            "Agent 2 (notebooks)",
            False,
            False,
            "Copier calendar.csv dans data/m5/",
        ),
        _file_info(
            "data/m5/sell_prices.csv",
            "Prix de vente hebdomadaires M5",
            "Agent 2 & Agent 3 (fallback)",
            False,
            False,
            "Copier sell_prices.csv dans data/m5/",
        ),
        _file_info(
            "outputs/agent2/models/random_forest_final.joblib",
            "Modèle Random Forest entraîné (~94 Mo)",
            "Agent 2 (DemandForecastingAgent.run)",
            False,
            False,
            "Placer random_forest_final.joblib dans outputs/agent2/models/",
        ),
        _file_info(
            "outputs/agent2/forecasts/agent2_demand_forecasts.json",
            "Prévisions 28 jours pour 600 séries (JSON)",
            "Agent 2 & Agent 3",
            True,
            True,
        ),
        _file_info(
            "outputs/agent2/forecasts/m5_forecasts_600_series.csv",
            "Prévisions 28 jours pour 600 séries (CSV)",
            "Agent 2",
            True,
            True,
        ),
        _file_info(
            "outputs/agent2/forecasts/m5_daily_forecasts.csv",
            "Prévisions agrégées par jour",
            "Agent 2",
            True,
            True,
        ),
        _file_info(
            "outputs/agent2/forecasts/m5_category_forecasts.csv",
            "Prévisions agrégées par catégorie",
            "Agent 2",
            True,
            True,
        ),
    ]

    downstream_files = [
        _file_info(
            "outputs/agent3/series_prices.csv",
            "Prix unitaires extraits pour les 600 séries",
            "Agent 3",
            True,
            True,
        ),
        _file_info(
            "outputs/agent3/agent3_rupture_signals.json",
            "Contrat JSON de simulation de rupture (SimPy)",
            "Agent 3 & Agent 4",
            True,
            True,
        ),
        _file_info(
            "outputs/agent3/series_risk.csv",
            "Tableau des risques de rupture par série",
            "Agent 3",
            True,
            True,
        ),
        _file_info(
            "outputs/agent4/agent4_recommendations.json",
            "Recommandations de contingence et comparaison des stratégies",
            "Agent 4",
            True,
            True,
        ),
        _file_info(
            "outputs/agent4/option_evaluations.csv",
            "Évaluations détaillées (série x stratégie)",
            "Agent 4",
            True,
            True,
        ),
    ]

    # Vérifier les fichiers Parquet préparés Agent 2
    parquet_dir = Config.OUTPUTS_DIR / "agent2" / "m5_prepared_parts"
    parquet_count = len(list(parquet_dir.glob("*.parquet"))) if parquet_dir.exists() else 0
    m5_files.append(
        {
            "name": "batch_001..153.parquet",
            "path": "outputs/agent2/m5_prepared_parts/*.parquet",
            "available": parquet_count > 0,
            "status": f"Disponible ({parquet_count} fichiers)" if parquet_count > 0 else "Manquant",
            "size_mb": None,
            "last_updated_utc": None,
            "record_count": parquet_count if parquet_count > 0 else 0,
            "role": "Partitions Parquet préparées M5 (59M lignes)",
            "dependent_agent": "Agent 2 (notebooks)",
            "required_for_ui": False,
            "add_instructions": "Générer via notebooks/agent2_01_exploration_preparation_m5.ipynb",
        }
    )

    all_files = ais_files + m5_files + downstream_files
    missing_files = [f for f in all_files if not f["available"]]

    return {
        "sources": [
            {
                "id": "marinecadastre_ais",
                "name": "MarineCadastre / NOAA (AIS)",
                "description": "Données AIS de trafic maritime (zone Ports de Los Angeles / Long Beach, 2016) analysées par l'Agent 1.",
                "data_type": "Séries spatio-temporelles AIS (CSV / JSON)",
                "status": "Opérationnel (outputs disponibles)" if any(f["name"] == "agent1_signals.json" and f["available"] for f in ais_files) else "Incomplet",
                "files": ais_files,
            },
            {
                "id": "m5_forecasting",
                "name": "M5 Forecasting (Walmart)",
                "description": "Historique des ventes de détail (FOODS, HOUSEHOLD, HOBBIES — 600 séries sélectionnées) et prévisions Random Forest à 28 jours (Agent 2).",
                "data_type": "Séries temporelles de ventes, calendrier, prix & modèle Joblib",
                "status": "Opérationnel (prévisions disponibles)" if any(f["name"] == "agent2_demand_forecasts.json" and f["available"] for f in m5_files) else "Incomplet",
                "files": m5_files,
            },
            {
                "id": "simulation_optimization",
                "name": "Contrats Simulation & Optimisation (Agents 3 & 4)",
                "description": "Sorties SimPy et évaluations coût/risque produites par les Agents 3 et 4.",
                "data_type": "JSON / CSV",
                "status": "Opérationnel",
                "files": downstream_files,
            },
        ],
        "summary": {
            "total_tracked": len(all_files),
            "available_count": len(all_files) - len(missing_files),
            "missing_count": len(missing_files),
            "missing_files": missing_files,
        },
    }

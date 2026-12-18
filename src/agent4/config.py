"""Configuration centrale de l'Agent 4 - Optimiseur-Contingence.

Les coûts logistiques ne sont pas fournis par les données du projet :
ce sont des HYPOTHÈSES paramétriques, exprimées en proportion du prix
unitaire (u.m. = unité monétaire des prix M5, soit des dollars).
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = PROJECT_ROOT / "outputs"

AGENT3_SIGNALS_FILE = OUTPUT_ROOT / "agent3" / "agent3_rupture_signals.json"

OUTPUT_DIR = OUTPUT_ROOT / "agent4"
AGENT4_RECOMMENDATIONS_FILE = OUTPUT_DIR / "agent4_recommendations.json"
OPTION_EVALUATIONS_FILE = OUTPUT_DIR / "option_evaluations.csv"
REPORT_FILE = OUTPUT_DIR / "rapport_recommandations.md"

AGENT_ID = "agent4_optimiseur_contingence"
AGENT_NAME = "Agent 4 - Optimiseur-Contingence"
SCHEMA_VERSION = "1.0.0"

# ---------------------------------------------------------------------
# Objectif d'optimisation
# ---------------------------------------------------------------------
SERVICE_TARGET = 0.97          # taux de service minimal visé par série
AT_RISK_MIN_LEVEL = "Modéré"   # séries analysées : niveau >= ce seuil
MIN_RELATIVE_GAIN = 0.02       # gain minimal (2 %) pour s'écarter de "aucune action"

# ---------------------------------------------------------------------
# Modèle de coûts
# ---------------------------------------------------------------------
HOLDING_RATE_ANNUAL = 0.25       # coût de possession annuel (% du coût d'achat)
STOCKOUT_GOODWILL = 0.5          # coût de rupture = marge x (1 + 0.5)

# ---------------------------------------------------------------------
# Catalogue d'options de contingence
#   iv : leviers de simulation (voir src.agent3.simulator.Intervention)
#   premium_* : surcoût en fraction du coût d'achat unitaire, appliqué aux
#               unités concernées ; fixed_cost : coût fixe par série (u.m.)
# ---------------------------------------------------------------------
OPTIONS = [
    {"id": "S0", "family": "S0", "family_label": "Aucune action",
     "label": "Aucune action", "iv": {},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.0, "fixed_cost": 0.0},

    # 1. Augmentation du stock de sécurité (+X jours de demande sur s et S)
    {"id": "S1_stock_2j", "family": "S1", "family_label": "Stock de sécurité",
     "label": "Stock de sécurité +2 jours",
     "iv": {"policy_extra_days": 2.0},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.0, "fixed_cost": 0.0},
    {"id": "S1_stock_4j", "family": "S1", "family_label": "Stock de sécurité",
     "label": "Stock de sécurité +4 jours",
     "iv": {"policy_extra_days": 4.0},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.0, "fixed_cost": 0.0},
    {"id": "S1_stock_7j", "family": "S1", "family_label": "Stock de sécurité",
     "label": "Stock de sécurité +7 jours",
     "iv": {"policy_extra_days": 7.0},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.0, "fixed_cost": 0.0},

    # 2. Fournisseur alternatif : commande d'urgence non touchée par le retard
    {"id": "S2_alt_4j", "family": "S2", "family_label": "Fournisseur alternatif",
     "label": "Fournisseur alternatif (4 j de couverture, délai 5 j)",
     "iv": {"emergency_days": 4.0, "emergency_lead": 5.0, "emergency_delay_factor": 0.0},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.15, "fixed_cost": 0.5},
    {"id": "S2_alt_8j", "family": "S2", "family_label": "Fournisseur alternatif",
     "label": "Fournisseur alternatif (8 j de couverture, délai 5 j)",
     "iv": {"emergency_days": 8.0, "emergency_lead": 5.0, "emergency_delay_factor": 0.0},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.15, "fixed_cost": 0.5},

    # 3. Changement d'itinéraire : retard réduit à 40 %, détour de 2 jours
    {"id": "S3_route", "family": "S3", "family_label": "Changement d'itinéraire",
     "label": "Changement d'itinéraire (retard x0,4, détour +2 j)",
     "iv": {"pipeline_delay_factor": 0.4, "pipeline_extra_days": 2.0,
            "window_delay_factor": 0.4, "window_extra_days": 2.0},
     "premium_pipeline": 0.06, "premium_window": 0.06,
     "premium_emergency": 0.0, "fixed_cost": 0.0},

    # 4. Accélération des livraisons
    {"id": "S4_priorite", "family": "S4", "family_label": "Accélération des livraisons",
     "label": "Déchargement prioritaire de la commande en transit (retard x0,5)",
     "iv": {"pipeline_delay_factor": 0.5},
     "premium_pipeline": 0.10, "premium_window": 0.0,
     "premium_emergency": 0.0, "fixed_cost": 0.0},
    {"id": "S4_express", "family": "S4", "family_label": "Accélération des livraisons",
     "label": "Fret express (3 j de couverture, délai 2 j)",
     "iv": {"emergency_days": 3.0, "emergency_lead": 2.0, "emergency_delay_factor": 0.0},
     "premium_pipeline": 0.0, "premium_window": 0.0,
     "premium_emergency": 0.80, "fixed_cost": 0.5},
]

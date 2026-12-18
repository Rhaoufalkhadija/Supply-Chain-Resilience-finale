"""Configuration centrale de l'Agent 3 - Simulateur-Rupture.

Ce module centralise les chemins, les hypothèses de simulation et les
paramètres du contrat JSON. Il ne réalise aucun traitement.

IMPORTANT : les jeux de données du projet (AIS et M5) ne contiennent ni
niveaux de stock, ni délais fournisseurs, ni coûts logistiques. Les
paramètres de la section 3 sont donc des HYPOTHÈSES DE MODÉLISATION
explicites, modifiables et testées en analyse de sensibilité (notebook 02).
"""

from pathlib import Path

# ---------------------------------------------------------------------
# 1. Chemins du projet
# ---------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = PROJECT_ROOT / "outputs"

# Entrées (contrats produits par les agents 1 et 2)
AGENT1_SIGNALS_FILE = OUTPUT_ROOT / "agent1" / "agent1_signals.json"
AGENT2_FORECASTS_JSON = (
    OUTPUT_ROOT / "agent2" / "forecasts" / "agent2_demand_forecasts.json"
)
AGENT2_FORECASTS_CSV = (
    OUTPUT_ROOT / "agent2" / "forecasts" / "m5_forecasts_600_series.csv"
)
M5_SELL_PRICES_FILE = PROJECT_ROOT / "data" / "m5" / "sell_prices.csv"

# Entrée dérivée : prix unitaire le plus récent de chaque série
SERIES_PRICES_FILE = OUTPUT_ROOT / "agent3" / "series_prices.csv"
PRICE_REFERENCE_WEEK = 11617  # semaine M5 contenant l'origine de prévision

# Sorties
OUTPUT_DIR = OUTPUT_ROOT / "agent3"
AGENT3_SIGNALS_FILE = OUTPUT_DIR / "agent3_rupture_signals.json"
AGENT3_SERIES_RISK_FILE = OUTPUT_DIR / "series_risk.csv"

# ---------------------------------------------------------------------
# 2. Identité et contrat de l'agent
# ---------------------------------------------------------------------
AGENT_ID = "agent3_simulateur_rupture"
AGENT_NAME = "Agent 3 - Simulateur-Rupture"
SCHEMA_VERSION = "1.0.0"

# ---------------------------------------------------------------------
# 3. Hypothèses de simulation (voir README / notebook 01)
# ---------------------------------------------------------------------
HORIZON_DAYS = 28            # aligné sur l'horizon de prévision de l'Agent 2
N_RUNS_DEFAULT = 200         # réplications Monte-Carlo par série
RANDOM_SEED = 42

# Demande : binomiale négative (Poisson-Gamma) de moyenne = prévision.
# Variance = mu + mu^2 / k ; k petit => forte sur-dispersion.
DEMAND_DISPERSION_K = 3.0

# Politique de réapprovisionnement (s, S), revue quotidienne
BASE_LEAD_TIME_DAYS = 7          # délai nominal fournisseur -> entrepôt
SERVICE_Z = 2.33                 # facteur de sécurité (~99 % de service par cycle)
ORDER_CYCLE_DAYS = 7             # S = s + demande moyenne de 7 jours

# État initial du système à l'origine de la prévision (jour 0)
# Couverture de stock initiale (en jours de demande) par catégorie M5.
INITIAL_COVERAGE_DAYS = {"FOODS": 5.0, "HOUSEHOLD": 6.0, "HOBBIES": 7.0}
DEFAULT_COVERAGE_DAYS = 6.0
# Une commande est déjà en transit (navire concerné par le retard) ;
# elle arrive nominalement ce jour-là et recomplète le stock jusqu'à S.
PIPELINE_ARRIVAL_DAY = 4.0

# Fenêtre de perturbation : les expéditions parties avant ce jour
# subissent le retard (le retard ne touche pas les commandes plus tardives).
DISRUPTION_WINDOW_DAYS = 14

# ---------------------------------------------------------------------
# 4. Pont Agent 1 -> retard de livraison (hypothèse documentée)
# ---------------------------------------------------------------------
# Catégorie AIS dont la durée est interprétée comme un retard potentiel.
AIS_DELAY_CATEGORY = "at_anchor"
# Part du temps d'attente observé qui se répercute sur nos livraisons.
AIS_PASSTHROUGH = 1.0
# Majoration par l'indice de congestion : retard x (1 + part d'heures
# de forte activité).
AIS_USE_CONGESTION_UPLIFT = True

# ---------------------------------------------------------------------
# 5. Scénarios nommés
# ---------------------------------------------------------------------
# kind: "none" (aucun retard), "ais" (rééchantillonnage des attentes AIS),
#       "ais_tail" (queue de distribution >= quantile), "fixed" (jours fixes)
SCENARIOS = {
    "nominal":  {"kind": "none", "label": "Nominal (aucune perturbation)"},
    "ais":      {"kind": "ais", "label": "Retard issu des signaux AIS (Agent 1)"},
    "ais_pire": {"kind": "ais_tail", "quantile": 0.75,
                 "label": "AIS - pire quartile des attentes"},
    "stress_7j": {"kind": "fixed", "delay_days": 7.0,
                  "label": "Stress : retard fixe de 7 jours"},
}
DEFAULT_SCENARIO = "ais"

# ---------------------------------------------------------------------
# 6. Niveaux de risque (probabilité de rupture sur l'horizon)
# ---------------------------------------------------------------------
# Le réseau nominal (service de 99 % par cycle) présente déjà ~12 % de
# probabilité de rupture sur 28 jours : ce niveau de base est jugé normal.
RISK_THRESHOLDS = [   # (borne supérieure exclusive, niveau)
    (0.25, "Faible"),
    (0.50, "Modéré"),
    (0.75, "Élevé"),
    (1.01, "Critique"),
]
RISK_ORDER = ["Faible", "Modéré", "Élevé", "Critique"]

# Coûts unitaires de référence (utilisés ici seulement pour l'exposition
# financière ; l'optimisation complète est dans l'Agent 4).
UNIT_COST_RATIO = 0.65  # coût d'achat = 65 % du prix de vente

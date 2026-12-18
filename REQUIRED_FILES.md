# REQUIRED_FILES.md — Fichiers volumineux exclus du ZIP et prérequis d'ajout

L'archive `Supply-Chain-Resilience.zip` contient **tout le code applicatif**, les **quatre agents**, l'**orchestrateur LangGraph**, les **notebooks** ainsi que les **outputs pré-calculés** permettant à l'application de fonctionner immédiatement dès le dézippage.

Les datasets bruts et les modèles volumineux ont été volontairement exclus de l'archive. Le tableau ci-dessous liste précisément chaque fichier absent et la marche à suivre pour l'ajouter si vous souhaitez réexécuter les pipelines d'entraînement ou de nettoyage amont.

---

## 1. Tableau récapitulatif des fichiers volumineux exclus

| Fichier exact | Emplacement attendu (relatif à la racine) | Rôle | Agent dépendant | Requis pour consulter l'UI ? | Comment l'ajouter |
|---|---|---|---|---|---|
| `1499365.csv` | `data/ais/1499365.csv` | Dataset AIS brut MarineCadastre / NOAA (ports LA / Long Beach, 2016) | Agent 1 (`ais_loader.py`, notebooks `agent1_01_*`) | **Non** (`agent1_signals.json` est fourni) | Copier le fichier CSV source AIS dans `data/ais/1499365.csv` |
| `cleaned_ais.csv` | `outputs/agent1/cleaned_ais.csv` (et `data/processed/cleaned_ais.csv` selon historique) | Observations AIS nettoyées utilisées pour régénérer le JSON Agent 1 | Agent 1 (`run_agent1()`) | **Non** (`agent1_signals.json` est fourni) | Générer via `notebooks/agent1_01_exploration_nettoyage_ais.ipynb` ou copier dans `outputs/agent1/cleaned_ais.csv` |
| `sales_train_evaluation.csv` | `data/m5/sales_train_evaluation.csv` | Historique complet des ventes M5 (30 490 séries) | Agent 2 (notebooks `agent2_01_*`, `agent2_02_*`) | **Non** (`agent2_demand_forecasts.json` est fourni) | Télécharger le dataset M5 Forecasting et copier dans `data/m5/` |
| `calendar.csv` | `data/m5/calendar.csv` | Calendrier M5 (événements, jours SNAP) | Agent 2 (notebooks) | **Non** | Copier `calendar.csv` dans `data/m5/` |
| `sell_prices.csv` | `data/m5/sell_prices.csv` | Prix unitaires hebdomadaires M5 | Agent 2 & Agent 3 (fallback) | **Non** (`outputs/agent3/series_prices.csv` est déjà fourni) | Copier `sell_prices.csv` dans `data/m5/` |
| `random_forest_final.joblib` | `outputs/agent2/models/random_forest_final.joblib` (~94,24 Mo) | Modèle Random Forest entraîné pour les 600 séries M5 | Agent 2 (`DemandForecastingAgent.run()`, `load_model()`) | **Non** (les prévisions JSON/CSV sont consultables sans ce fichier) | Copier `random_forest_final.joblib` dans `outputs/agent2/models/` (ou le régénérer via `notebooks/agent2_02_modelisation_prevision_demande.ipynb`) |
| `batch_001.parquet` ... `batch_153.parquet` | `outputs/agent2/m5_prepared_parts/` | Partitions Parquet préparées (59M lignes M5) | Agent 2 (`load_prepared_sample()`) | **Non** | Régénérer via `notebooks/agent2_01_exploration_preparation_m5.ipynb` |

---

## 2. Comportement de l'application sans ces fichiers

- **Pages 1 à 8 pleinement opérationnelles dès l'installation** grâce aux sorties pré-calculées présentes dans `outputs/agent1/`, `outputs/agent2/forecasts/`, `outputs/agent3/` et `outputs/agent4/`.
- **Agent 3 (SimPy)** et **Agent 4 (Optimiseur)** s'exécutent réellement en direct (simulations Monte-Carlo, `Simulate Strategy`, `Validate Strategy`, workflow LangGraph avec `run_upstream=False`) sans aucun fichier supplémentaire.
- **Erreurs explicites (HTTP 424)** : si vous demandez depuis l'interface la réexécution amont de l'Agent 1 (`POST /api/agents/agent1/run`) ou l'exécution du modèle Agent 2 (`POST /api/agents/agent2/run`), l'API retourne un message détaillant exactement le fichier manquant attendu sans bloquer le reste de la plateforme.

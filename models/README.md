# Modèles entraînés (Agent 2)

Placer ici (ou dans `outputs/agent2/models/`, chemin configuré dans `src/agent2/config.py`) le modèle entraîné :
- **`random_forest_final.joblib`** (~94,24 Mo, généré par `notebooks/agent2_02_modelisation_prevision_demande.ipynb`).

Note : L'application consulte les prévisions existantes dans `outputs/agent2/forecasts/` même si ce fichier est absent. Il n'est requis que pour exécuter `DemandForecastingAgent.run()` ou `load_model()`.

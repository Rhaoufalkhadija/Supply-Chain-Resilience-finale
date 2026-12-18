# PROJECT_MANIFEST.md — Inventaire et structure du projet

Ce document décrit l'architecture complète de **SupplyChain Intelligence** et distingue les composants inclus dans l'archive ZIP de ceux exclus en raison de leur volume.

---

## 1. Arborescence livrée dans le ZIP

```text
Supply-Chain-Resilience/
├── backend/                          # Backend REST Flask (nouveau)
│   ├── app/
│   │   ├── __init__.py               # Factory Flask + CORS + gestionnaires d'erreurs + init SQLite
│   │   ├── config.py                 # Configuration pathlib + variables d'environnement (.env)
│   │   ├── database/
│   │   │   └── db.py                 # Couche SQLite (simulations, validations, workflows, logs)
│   │   ├── integrations/
│   │   │   ├── agent1_adapter.py     # Adaptateur Agent 1 (cache JSON, filtres, carte, vérif upstream)
│   │   │   ├── agent2_adapter.py     # Adaptateur Agent 2 (prévisions, métriques validation, état modèle)
│   │   │   ├── agent3_adapter.py     # Adaptateur Agent 3 (moteur SimPy, filtres catégorie, courbes stock)
│   │   │   └── agent4_adapter.py     # Adaptateur Agent 4 (recommandations, Simulate/Validate Strategy)
│   │   ├── orchestration/
│   │   │   └── workflow_service.py   # Exécution asynchrone du graphe LangGraph existant + suivi SQLite
│   │   ├── routes/
│   │   │   ├── dashboard_bp.py       # /api/health, /api/dashboard/summary
│   │   │   ├── maritime_bp.py        # /api/maritime/*
│   │   │   ├── forecast_bp.py        # /api/forecast/*
│   │   │   ├── simulation_bp.py      # /api/inventory/summary, /api/simulation/*
│   │   │   └── core_bp.py            # /api/risks, /api/recommendations/*, /api/workflow/*, /api/agents/*, /api/data-sources
│   │   ├── schemas/
│   │   │   └── validators.py         # Validation stricte des entrées API
│   │   └── services/
│   │       ├── dashboard_service.py  # Agrégation KPI, graphiques et Gemini optionnel
│   │       ├── risk_service.py       # Registre unifié des risques & Matrice 2D Agent 3
│   │       └── data_sources_service.py # Audit des fichiers disponibles / manquants
│   ├── tests/
│   │   └── test_api.py               # Suite pytest bout-en-bout
│   ├── requirements.txt              # Dépendances Python
│   └── run.py                        # Lanceur serveur Flask
├── frontend/                         # Frontend React + Vite + Tailwind (nouveau)
│   ├── src/
│   │   ├── components/               # KpiCard, SeverityBadge, StatusBlocks, LeafletMap
│   │   ├── layouts/                  # MainLayout (sidebar fixe + topbar)
│   │   ├── pages/                    # Les 8 pages fonctionnelles
│   │   ├── services/                 # Client Axios (api.js)
│   │   ├── styles/                   # Tailwind + Leaflet CSS (index.css)
│   │   ├── App.jsx                   # Routage React Router
│   │   └── main.jsx                  # Point d'entrée React
│   ├── index.html
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   └── vite.config.js
├── src/                              # Code source ORIGINAL des 4 agents & orchestrateur (intact)
│   ├── agent1/
│   ├── agent2/
│   ├── agent3/
│   ├── agent4/
│   └── orchestrator/
├── notebooks/                        # 10 notebooks Jupyter ORIGINAUX (intacts)
├── outputs/                          # Outputs pré-calculés ORIGINAUX (intacts)
│   ├── agent1/
│   ├── agent2/forecasts/
│   ├── agent3/
│   └── agent4/
├── data/                             # Dossiers d'accueil pour datasets bruts (README.md + .gitkeep)
├── models/                           # Dossier d'accueil modèles (README.md + .gitkeep)
├── .env.example
├── .gitignore
├── start.bat
├── README.md
├── REQUIRED_FILES.md
├── PROJECT_MANIFEST.md
└── TEST_REPORT.md
```

---

## 2. Éléments exclus du ZIP

- `frontend/node_modules/` et `frontend/dist/` (régénérables via `npm install` et `npm run build`).
- `__pycache__/`, `.pytest_cache/`, bases SQLite locales `*.db` générées pendant les tests.
- Datasets bruts et intermédiaires volumineux listés dans `REQUIRED_FILES.md` (`data/ais/1499365.csv`, `data/m5/*.csv`, `outputs/agent1/cleaned_ais.csv`, `outputs/agent2/models/random_forest_final.joblib`, `outputs/agent2/m5_prepared_parts/*.parquet`).

---

## Ajouts de la revue (version actuelle)

| Fichier / dossier | Rôle |
|---|---|
| `backend/app/orchestration/locks.py` | Verrou partagé : un seul traitement lourd des agents à la fois |
| `backend/tests/test_review_fixes.py` | Tests d'exactitude des KPI, de cohérence avec les agents, de workflow et d'erreurs HTTP |
| `backend/tests/make_frontend_fixtures.py` | Génère `frontend/src/__tests__/fixtures.json` à partir des vraies réponses de l'API |
| `frontend/src/__tests__/` | Test d'affichage des 8 pages React (Vitest + Testing Library) avec les données réelles |
| `frontend/dist/` | Interface construite, servie par Flask sans Node.js |
| `tests/agent1..agent4`, `tests/orchestrator` | Tests unitaires des agents et du graphe LangGraph |
| `tests/test_objectifs_projet.py` | Test d'acceptation : objectifs de la fiche projet, avec preuves mesurables |
| `scripts/verifier_resultats.py` | Contrôle automatique des résultats des agents 3 et 4 (20 contrôles) |
| `start.bat` / `start_dev.bat` | Démarrage en un clic (Flask seul) / mode développement (Flask + Vite) |
| `pytest.ini` | Configuration pytest (agents + backend) |

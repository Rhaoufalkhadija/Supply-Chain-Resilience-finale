# SupplyChain Intelligence

**AI-Powered Supply Chain Resilience & Forecasting Platform**

Plateforme Full Stack d'aide à la décision Supply Chain reposant sur l'orchestration multi-agents de quatre agents intelligents existants (surveillance maritime AIS, prévision de la demande M5, simulation à événements discrets SimPy et optimisation de stratégies de contingence).

---

## 1. Présentation du projet

Les chaînes d'approvisionnement sont exposées aux perturbations maritimes (attentes au mouillage, congestion portuaire, anomalies de navigation) et aux variations de demande pouvant entraîner des ruptures de stock.

L'application **SupplyChain Intelligence** permet de :
1. Surveiller les signaux maritimes externes (Agent 1).
2. Consulter et explorer les prévisions de demande à 28 jours (Agent 2).
3. Simuler dynamiquement l'impact de perturbations sur les stocks via **SimPy** (Agent 3).
4. Centraliser les risques détectés et les analyser dans une matrice probabilité × impact.
5. Comparer, tester en simulation (`Simulate Strategy`) et valider (`Validate Strategy`) des stratégies de contingence (Agent 4).
6. Orchestrer et suivre le workflow complet via le graphe **LangGraph** existant.

> **Principe fondamental :** l'application réutilise les quatre agents existants (`src/agent1..4`) et l'orchestrateur LangGraph (`src/orchestrator/`) : aucun agent n'est recréé et aucun modèle n'est réentraîné. Les seules modifications apportées aux agents sont la **correction d'un défaut du simulateur de l'Agent 3** et des **paramètres optionnels** (périmètre, horizon, délai, stock initial) dont les valeurs par défaut reproduisent le comportement d'origine (voir §13).

---

## 2. Architecture technique

- **Frontend :** React 18, Vite 6, Tailwind CSS, React Router, Axios, Recharts, Leaflet (carte DarkMatter), Lucide Icons, police Inter.
- **Backend :** Python, Flask, Flask-CORS, architecture REST modulaire (blueprints, services, adaptateurs d'intégration, validation d'entrées, `pathlib`).
- **Persistance :** SQLite (`backend/app/database/supply_chain.db`) avec configuration par `DATABASE_URL` permettant une évolution directe vers PostgreSQL.
- **Orchestration IA :** Graphe `LangGraph` existant (`src/orchestrator/graph.py`), avec exécution asynchrone suivie en base et logs par agent. API Gemini facultative pour la synthèse en langage naturel (si `GEMINI_API_KEY` est configurée dans `.env`).

---

## 3. Structure des dossiers

- `frontend/` : interface React (8 pages, composants réutilisables, layout control tower).
- `backend/` : API Flask, adaptateurs `integrations/`, orchestration `orchestration/`, base `database/`, tests `tests/`.
- `src/` : code source original des 4 agents et du graphe LangGraph.
- `outputs/` : résultats pré-calculés (`agent1/`, `agent2/forecasts/`, `agent3/`, `agent4/`).
- `notebooks/` : notebooks Jupyter de documentation et modélisation.
- `data/` & `models/` : emplacements d'accueil pour les fichiers volumineux (voir `REQUIRED_FILES.md`).

---

## 4. Rôle des huit pages

1. **Executive Dashboard (`/`)** : vue globale avec 6 cartes KPI, courbes de demande et d'évolution des stocks, répartition des risques, historique des alertes AIS, perturbations maritimes, dernières alertes et synthèse IA.
2. **Maritime Monitoring (`/maritime`)** : connectée à l'Agent 1 — carte Leaflet interactive des positions AIS, graphique de congestion quotidienne, filtrage et pagination des séquences d'attente et anomalies Isolation Forest.
3. **Demand Forecasting (`/forecasting`)** : connectée à l'Agent 2 — sélection par catégorie, magasin, série M5 et horizon (1–28 jours), comparaison par catégorie et tableau des performances réelles (MAE, RMSE, WAPE ; RMSSE/Bias affichés « Non disponible » si absents).
4. **Inventory & Simulation (`/simulation`)** : connectée au moteur SimPy de l'Agent 3 — formulaire de scénario (natif ou retard personnalisé, filtre par catégorie/série, personnalisation optionnelle du stock initial via l'adaptateur), courbes de stock P10/moyenne vs nominal, dates de rupture P50 et historique SQLite.
5. **Risk Management (`/risks`)** : registre unifié des risques Agent 1 & Agent 3, filtres par criticité (`Critique`, `Élevé`, `Modéré`, `Faible`), et matrice 2D Probabilité × Impact calculée sur les sorties réelles de l'Agent 3.
6. **AI Recommendations (`/recommendations`)** : connectée à l'Agent 4 — comparaison des 9 stratégies de contingence, recommandations série par série, bouton **Simulate Strategy** (test direct via SimPy) et **Validate Strategy** (enregistrement local SQLite sans action fournisseur externe).
7. **AI Agents Center (`/agents`)** : statut réel des 4 agents, schéma visuel du workflow LangGraph, lancement asynchrone du workflow global, suivi des étapes, rapport Markdown final et journaux techniques.
8. **Data Sources (`/data-sources`)** : audit des datasets MarineCadastre/NOAA et M5, décompte d'enregistrements, tailles et tableau explicite des fichiers volumineux manquants.

---

## 5. Rôle des quatre agents existants

- **Agent 1 (`src/agent1/`)** : nettoyage AIS, détection d'attentes (`at_anchor`, `moored`, `low_speed_other_status`), anomalies Isolation Forest et congestion horaire (`agent1_signals.json`).
- **Agent 2 (`src/agent2/`)** : prévisions de demande à 28 jours sur 600 séries M5 par Random Forest (`agent2_demand_forecasts.json`, `m5_forecasts_600_series.csv`).
- **Agent 3 (`src/agent3/`)** : simulation Monte-Carlo SimPy sous politique `(s, S)` reliant les retards AIS à la probabilité de rupture et aux unités perdues.
- **Agent 4 (`src/agent4/`)** : évaluation coût/risque de 9 leviers de contingence (stock de sécurité, fournisseur alternatif, changement d'itinéraire, livraison accélérée) et sélection de la stratégie optimale par série.

---

## 6. Communication Frontend / Backend

Le frontend communique exclusivement avec Flask via Axios (`/api/*`, proxifié par Vite vers `http://127.0.0.1:5000/api` en développement). Le frontend n'accède jamais directement aux fichiers Python, CSV, JSON ou modèles.

---

## 7. Fichiers volumineux à ajouter (optionnel pour consultation)

Consultez [`REQUIRED_FILES.md`](./REQUIRED_FILES.md) pour la liste exacte (`data/ais/1499365.csv`, `outputs/agent1/cleaned_ais.csv`, `data/m5/*.csv`, `outputs/agent2/models/random_forest_final.joblib`, `outputs/agent2/m5_prepared_parts/*.parquet`). L'application fonctionne dès l'extraction grâce aux sorties déjà présentes dans `outputs/`.

---

## 8. Configuration de l'environnement (Windows PowerShell)

```powershell
Copy-Item .env.example .env
```

Modifiez `.env` si besoin (`FLASK_PORT`, `CORS_ORIGINS`, ou `GEMINI_API_KEY` facultative). Ne placez jamais de clé API réelle dans un dépôt public.

---

## 9. Installation des dépendances (Windows PowerShell)

### Backend Python
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

### Frontend React
```powershell
cd frontend
npm install
cd ..
```

---

## 10. Commandes de lancement

### Option A — Application complète en un clic (recommandé)
Double-cliquez sur `start.bat`. Le script installe les dépendances Python au premier lancement, utilise l'interface React déjà construite (`frontend/dist`, servie directement par Flask, **sans Node.js**) et ouvre **http://127.0.0.1:5000**.

### Option B — Mode développement (Flask + Vite avec rechargement à chaud)
Double-cliquez sur `start_dev.bat` (Node.js 18+ requis) : l'interface est alors sur **http://127.0.0.1:5173**.

### Option C — Manuellement (2 terminaux PowerShell)

**Terminal 1 (Backend Flask) :**
```powershell
python backend\run.py
```

**Terminal 2 (Frontend Vite) :**
```powershell
cd frontend
npm run dev
```

Accédez ensuite à l'application sur : **http://127.0.0.1:5173** (mode développement) ou **http://127.0.0.1:5000** (interface construite : `cd frontend && npm run build`).

---

## 11. Exécution des tests

```powershell
# Tous les tests Python : agents 1 à 4, orchestrateur LangGraph, test d'acceptation du projet, API Flask
python -m pytest -v

# Seulement le backend de l'application (API, KPI, workflow)
python -m pytest backend\tests -v

# Seulement le test d'acceptation (objectifs de la fiche projet) et le contrôle des résultats
python -m pytest tests\test_objectifs_projet.py -v
python scripts\verifier_resultats.py

# Frontend : affichage des 8 pages avec les vraies réponses de l'API, puis build de production
cd frontend
npm run test
npm run build
```

> Les tests `tests/agent2/test_forecasting.py` ont besoin du modèle `outputs/agent2/models/random_forest_final.joblib` (non inclus dans l'archive).

---

## 12. Résolution des erreurs fréquentes

- **`ModuleNotFoundError: No module named 'flask_cors'`** : exécuter `pip install -r backend\requirements.txt`.
- **Erreur HTTP 424 sur Agent 1 ou Agent 2 lors d'un clic sur « Exécuter / Vérifier »** : comportement normal si `outputs/agent1/cleaned_ais.csv` ou `outputs/agent2/models/random_forest_final.joblib` n'a pas encore été ajouté (voir `REQUIRED_FILES.md`). Les pages restent consultables via les outputs existants.
- **Port 5000 ou 5173 déjà utilisé** : ajustez `FLASK_PORT` dans `.env` ou fermez le processus occupant le port.
- **Carte Leaflet sans fond de carte** : vérifiez la connexion Internet (tuiles CARTO DarkMatter / OpenStreetMap) ; les marqueurs et l'emprise AIS restent fonctionnels.

---

## 13. Revue et corrections (version actuelle)

Cette version a fait l'objet d'une revue complète (agents, notebooks, KPI, workflow, interface). Détail et résultats des tests : [`TEST_REPORT.md`](./TEST_REPORT.md).

**Corrigé dans les agents**
- **Agent 3 (simulateur SimPy)** : une journée de ventes durait 1,5 jour de temps simulé au lieu de 1, ce qui **sous-estimait l'effet des retards**. Corrigé et protégé par des tests (trajectoire de stock calculée à la main).
- Réseau nominal recalibré (service de 99 % par cycle) et seuils de risque alignés : Faible < 25 %, Modéré 25–50 %, Élevé 50–75 %, Critique ≥ 75 %.
- **Agent 1** : période d'étude réduite à l'année des données (2016) ; ses tests utilisent désormais des dates 2016.
- **Notebook `agent2_02`** : `X_train`, `y_train` et `calculate_metrics` n'étaient définis dans aucune cellule (le notebook ne fonctionnait que par l'ordre d'exécution manuel). Cellules reconstruites et validées sur les données M5 (forme `(1 131 000, 21)` ; baseline MAE 1,1212 / RMSE 2,3379 / WAPE 86,67 %, identiques aux sorties enregistrées).
- Notebooks, sorties (`outputs/agent3`, `agent4`, `pipeline`) et limites ré-exécutés avec le simulateur corrigé.

**Corrigé dans l'application**
- Erreurs HTTP : les routes inconnues renvoient 404 / 405 (et non 500).
- Tableau de bord : la courbe de stock « scénario » n'est plus fabriquée (nominal × taux de service) ; c'est une **vraie simulation SimPy** du portefeuille.
- Page Risques : seuils et comptes issus des agents ; les attentes AIS (événements) sont comptées à part des risques produits.
- Page Recommandations : le nombre de séries n'est plus écrit en dur.
- Workflow : exécutions **sérialisées** (verrou), Agent 3 partagé réutilisé, jamais d'écrasement des sorties officielles. Le bouton « Run » de l'Agent 4 exécute désormais le vrai optimiseur.
- Interface servie directement par Flask (`frontend/dist`) ; débogueur Flask désactivé par défaut.

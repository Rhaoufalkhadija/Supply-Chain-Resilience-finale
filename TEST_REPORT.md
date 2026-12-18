# TEST_REPORT.md — Revue de l'application et des agents

Revue complète : agents 1 à 4, notebooks, KPI, workflow LangGraph, API Flask et interface React.
Toutes les valeurs ci-dessous proviennent des exécutions réelles faites pendant la revue.

---

## 1. Défauts trouvés et corrigés

| # | Zone | Défaut | Correction | Protégé par |
|---|---|---|---|---|
| 1 | **Agent 3 – simulateur** | Après le premier jour, une journée de ventes durait **1,5 jour** de temps simulé : les retards pesaient environ un tiers de moins que prévu, les risques de rupture étaient **sous-estimés** (ex. 12,7 % au lieu de ≈ 29 % de rupture moyenne avec les retards AIS). | `simulator.py` : une journée = exactement 1 jour (ventes à `d − 0,5`). Réseau nominal recalibré (z = 2,33) et seuils de risque 25 / 50 / 75 %. | Test de trajectoire de stock calculée à la main (échoue si le défaut est réintroduit) |
| 2 | Sorties et notebooks 3, 4, intégration | Chiffres issus de l'ancien simulateur (« 204 actions », etc.). | `outputs/agent3`, `agent4`, `pipeline` régénérés ; 5 notebooks ré-exécutés sans erreur ; ancien dossier `outputs/agent3/pipeline` supprimé (il masquait la référence à jour). | Test d'acceptation, `scripts/verifier_resultats.py` |
| 3 | **Notebook `agent2_02`** | `X_train`, `y_train` et `calculate_metrics` n'étaient définis dans **aucune** cellule : le notebook ne fonctionnait que par l'ordre d'exécution manuel (« Restart & Run All » échouait). | Cellules reconstruites et **validées sur les données M5** : `X_train` = (1 131 000, 21) ; baseline MAE 1,1212 / RMSE 2,3379 / WAPE 86,67 %, identiques aux sorties enregistrées. | Test d'acceptation (notebooks sans erreur) + analyse statique de l'ordre des cellules |
| 4 | Agent 1 – configuration | `STUDY_END_DATE = 2026-12-31` alors que les données sont de 2016 ; son test de nettoyage échouait. | Fenêtre 2016-01-01 → 2016-12-31 ; dates des tests en 2016. | `tests/agent1` (37 tests) |
| 5 | API – erreurs HTTP | Une route inconnue ou une mauvaise méthode renvoyait **500** (le gestionnaire global masquait les 404/405). | Gestionnaire `HTTPException` : 404 / 405 corrects, au format JSON. | `test_unknown_route_and_wrong_method_are_not_500` |
| 6 | Tableau de bord – courbe de stock | La courbe « scénario » était **fabriquée** (nominal × taux de service global) quand aucune simulation n'existait. | Vraie simulation SimPy du portefeuille (600 séries, scénario de l'Agent 3), mise en cache et préchauffée au démarrage. | `test_dashboard_stock_curve_is_a_real_simpy_simulation` |
| 7 | Page Risques | Seuils 10/30/60 % écrits en dur (incohérents avec l'Agent 3) ; comptes « Critique » mélangeant produits et attentes AIS. | Seuils lus dans la configuration de l'Agent 3 ; événements AIS comptés à part. | `test_risk_matrix_uses_agent3_thresholds_and_counts` |
| 8 | Page Recommandations | « 414 séries à risque » écrit en dur (valeur de l'ancien simulateur). | Nombre issu de l'Agent 4. | Test frontend dédié |
| 9 | Workflow | Deux lancements simultanés se partageaient un cache global (risque de mélanger les résultats des agents). | Exécutions sérialisées par un verrou ; Agent 3 partagé réutilisé. | `test_workflow_keeps_official_outputs_and_runs_are_serialized` |
| 10 | Bouton « Run » de l'Agent 4 | Il simulait une stratégie fixe au lieu d'exécuter l'agent. | Il exécute réellement l'Agent 3 puis l'optimiseur de l'Agent 4 (sans écraser les sorties officielles). | `test_run_agent4_button_executes_the_real_optimizer` |
| 11 | Test existant | `test_api.py` comparait à la valeur figée 204. | Comparaison avec la sortie de l'Agent 4. | `test_api.py` |
| 12 | Démarrage / livraison | Débogueur Flask actif par défaut ; `start.bat` sans environnement virtuel ; `node_modules` (139 Mo), `.pytest_cache` et la base SQLite livrés dans le zip ; interface non servie par Flask. | Débogueur désactivé par défaut ; `start.bat` (Flask seul, sans Node) et `start_dev.bat` ; interface construite servie par Flask ; fichiers inutiles retirés. | — |

---

## 2. Ce qui a été vérifié et jugé correct

- **KPI du tableau de bord** : identiques aux fichiers des agents (risques actifs, recommandations, pertes attendues, CA menacé, demande prévue 22 951,99).
- **Simulations de l'application = agents** : la simulation d'une catégorie reproduit exactement les résultats officiels de l'Agent 3 ; la simulation d'une stratégie reproduit les évaluations de l'Agent 4 (service et coût, écart nul).
- **Workflow LangGraph** : ordre Agent 1 + Agent 2 → Agent 3 → Agent 4 → rapport, 5 étapes complétées, sorties officielles intactes (empreintes identiques avant/après).
- **Contrat frontend / backend** : les 26 appels de l'interface correspondent à des routes Flask existantes.
- **Prévision de l'Agent 2** : volume total prévu à +5,6 % des 28 derniers jours réels, corrélation par série 0,99.
- **Optimiseur** : pour chacune des séries, l'action recommandée est bien la moins chère atteignant la cible de service (recalcul indépendant).

---

## 3. Résultats des tests

| Suite | Commande | Résultat |
|---|---|---|
| Agents 1 à 4, orchestrateur, acceptation | `python -m pytest tests` | **112 réussis**, 1 ignoré, 2 échecs attendus* |
| Test de réalisme de la prévision (ventes M5) | `pytest tests/test_objectifs_projet.py -k realiste` | **réussi** (ignoré si `data/m5/sales_train_evaluation.csv` est absent) |
| Backend Flask (API, KPI, workflow) | `python -m pytest backend/tests` | **18 réussis** |
| Contrôle des résultats | `python scripts/verifier_resultats.py` | **20 / 20** |
| Frontend (8 pages avec les vraies réponses de l'API) | `cd frontend && npm run test` | **11 réussis** |
| Build de production | `npm run build` | réussi |

\* `tests/agent2/test_forecasting.py` (2 tests) exige `outputs/agent2/models/random_forest_final.joblib`, non inclus dans l'archive : ils passent quand le modèle est présent.

---

## 4. Résultats actuels des agents (scénario « AIS », 200 réplications)

| Indicateur | Valeur |
|---|---|
| Probabilité moyenne de rupture | ≈ 12 % (sans perturbation) → ≈ 29 % (retards AIS) |
| Unités perdues attendues | ≈ 197 → ≈ 1 314 |
| Niveaux de risque | Faible 232 · Modéré 338 · Élevé 30 · Critique 0 |
| Séries analysées par l'Agent 4 | 368 ; pertes 1 226 → 500 unités ; cible de 97 % atteinte pour 297 séries |
| Bilan de coût (scénario AIS) | surcoût net ≈ 711 u.m. (prix de la garantie de service) ; **gain net positif** en scénarios sévères |

---

## 5. Limites connues (non vérifiables ou à surveiller)

- **Rendu visuel** : l'affichage réel dans un navigateur n'a pas pu être contrôlé ici (tests faits avec jsdom et les vraies données) ; les scripts `.bat` n'ont pas été exécutés sous Windows.
- **Relance des agents 1 et 2** depuis l'application : nécessite `cleaned_ais.csv` et le modèle `.joblib` (absents de l'archive) ; les messages d'erreur 424 explicites ont été vérifiés. Le notebook `agent2_02` est reproductible, mais son entraînement complet n'a pas été relancé : à refaire une fois sur votre machine.
- Stocks initiaux, délais fournisseurs et coûts sont des **hypothèses** (`src/agent3/config.py`, `src/agent4/config.py`) ; le lien attente AIS → retard est un scénario.
- Certaines attentes au mouillage atteignent 32 jours (navires probablement à l'arrêt) et alourdissent les scénarios AIS.
- Les seuils d'affichage des alertes AIS (≥ 12 h, ≥ 24 h, ≥ 48 h) sont des règles d'affichage de l'application, pas des valeurs de l'Agent 1.
- Le bundle JavaScript dépasse 500 Ko (avertissement Vite sans conséquence fonctionnelle).

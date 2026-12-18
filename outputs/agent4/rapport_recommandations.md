# Rapport de recommandations — Agent 4 (Optimiseur-Contingence)

**Scénario :** Retard fixe de 7.0 jours  
**Cible de service :** 97% par produit  
**Réplications Monte-Carlo :** 100

## 1. Constat

592 séries sur 600 présentent un risque ≥ Modéré et ont été optimisées. Sans action, la perte attendue est de **5364 unités** et seules 0 séries respectent la cible de service.

## 2. Recommandation

Avec les actions recommandées série par série, la perte attendue tombe à **853 unités** (4511 évitées) et 170 séries respectent la cible.
Le coût total attendu passe de 9351 à 4578 u.m. : **gain net de 4773 u.m.** (surcoûts d'actions inclus : 2697 u.m.).

Répartition des actions recommandées :

- Fournisseur alternatif : 574 séries
- Accélération des livraisons : 18 séries

Si une seule stratégie devait être appliquée à tous les produits à risque (cible de service agrégée), la meilleure serait **Fournisseur alternatif (8 j de couverture, délai 5 j)** (taux de service 96.3%, coût 4535 u.m.).

## 3. Comparaison des stratégies (application uniforme)

| Stratégie | Taux de service | Unités perdues | Coût total (u.m.) | Séries à la cible |
|---|---|---|---|---|
| Aucune action | 76.6% | 5364 | 9351 | 0/592 |
| Stock de sécurité +2 jours | 81.5% | 4228 | 7604 | 0/592 |
| Stock de sécurité +4 jours | 83.4% | 3793 | 7025 | 0/592 |
| Stock de sécurité +7 jours | 83.7% | 3736 | 6961 | 0/592 |
| Fournisseur alternatif (4 j de couverture, délai 5 j) | 88.6% | 2613 | 6098 | 3/592 |
| Fournisseur alternatif (8 j de couverture, délai 5 j) | 96.3% | 853 | 4535 | 170/592 |
| Changement d'itinéraire (retard x0,4, détour +2 j) | 84.8% | 3481 | 8821 | 0/592 |
| Déchargement prioritaire de la commande en transit (retard x0,5) | 85.4% | 3338 | 8614 | 0/592 |
| Fret express (3 j de couverture, délai 2 j) | 86.1% | 3175 | 10912 | 5/592 |

## 4. Produits prioritaires (plus fort gain)

| Série | Action recommandée | Service avant → après | Gain (u.m.) |
|---|---|---|---|
| FOODS_2_183_WI_2_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 69.9% → 96.8% | 307.6 |
| FOODS_3_555_TX_2_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 67.9% → 95.2% | 237.6 |
| HOUSEHOLD_1_053_WI_3_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 75.7% → 97.9% | 186.7 |
| FOODS_3_702_WI_3_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 68.7% → 95.8% | 147.5 |
| FOODS_3_764_CA_1_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 69.0% → 96.1% | 120.4 |
| FOODS_2_183_TX_2_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 71.2% → 94.7% | 113.4 |
| FOODS_3_499_CA_2_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 69.7% → 96.1% | 101.3 |
| FOODS_3_499_TX_2_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 70.9% → 97.2% | 98.7 |
| HOUSEHOLD_1_040_TX_1_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 74.5% → 96.4% | 70.7 |
| HOUSEHOLD_1_514_TX_2_evaluation | Fournisseur alternatif (8 j de couverture, délai 5 j) | 74.0% → 97.2% | 69.9 |

## 5. Limites

- Les coûts (possession, rupture, primes de transport) sont des hypothèses paramétriques en proportion du prix M5 ; ils doivent être remplacés par les coûts réels de l'entreprise avant toute décision.
- L'efficacité des stratégies (fournisseur alternatif, itinéraire, fret express) est modélisée par des leviers simples (délai, réduction du retard) ; aucune donnée réelle sur ces alternatives n'est disponible dans le projet.
- Les recommandations héritent des limites de l'Agent 3 : stocks initiaux, délais nominaux et lien AIS -> retard sont des hypothèses.
- Seules les séries de niveau de risque >= Modéré sont optimisées ; les autres restent sans action.
- L'optimisation est faite série par série (pas de contrainte de capacité d'entrepôt ni de budget global).

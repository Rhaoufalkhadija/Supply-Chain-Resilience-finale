"""Vérification automatique des résultats des Agents 3 et 4.

Lancer depuis la racine du projet :
    python scripts/verifier_resultats.py

Le script contrôle (1) les entrées, (2) la cohérence interne de l'Agent 3,
(3) le comportement attendu de la simulation, (4) la cohérence de l'Agent 4
et (5) la correspondance avec les « résultats attendus » de la fiche projet.
Il se termine avec un code 1 si un contrôle échoue.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from src.agent3 import config as cfg3
from src.agent3.agent import RuptureSimulatorAgent
from src.agent3.data_loading import (
    load_agent1_signals, load_agent2_forecasts, reconcile_forecasts,
)
from src.agent3.signal_generator import validate_payload
from src.agent4 import config as cfg4
from src.agent4.evaluator import evaluate_options

RESULTS = []


def check(group, name, ok, detail=""):
    RESULTS.append((group, name, bool(ok), detail))
    print(f"  [{'OK' if ok else 'ÉCHEC'}] {name}" + (f"  ({detail})" if detail else ""))
    return ok


def load(path):
    if not path.exists():
        print(f"\nFichier introuvable : {path}\nLancez d'abord : python -m src.agent3.agent puis python -m src.agent4.agent")
        sys.exit(2)
    return json.loads(path.read_text(encoding="utf-8"))


p3 = load(cfg3.AGENT3_SIGNALS_FILE)
p4 = load(cfg4.AGENT4_RECOMMENDATIONS_FILE)
sig = p3["stockout_signals"]
m3, s4 = p3["metrics"], p4["summary"]
recs = p4["recommendations"]

# ------------------------------------------------------------------
print("\n1. Entrées (Agents 1 et 2)")
a1 = load_agent1_signals()
n_anchor = sum(1 for s in a1["waiting_signals"] if s["waiting_category"] == "at_anchor")
check("Entrées", "Agent 1 : attentes au mouillage disponibles", n_anchor > 0, f"{n_anchor} attentes")
fc, meta = load_agent2_forecasts()
check("Entrées", "Agent 2 : 600 séries x 28 jours",
      fc["series_id"].nunique() == 600 and fc.groupby("series_id").size().eq(28).all())
gap = reconcile_forecasts(fc, meta)
check("Entrées", "Agent 2 : somme des séries = totaux journaliers publiés", gap < 0.05, f"écart max {gap:.4f}")

# ------------------------------------------------------------------
print("\n2. Agent 3 — cohérence du contrat")
try:
    validate_payload(p3)
    ok = True
except ValueError as exc:
    ok = False
check("Agent 3", "Contrat JSON valide", ok)
check("Agent 3", "600 signaux, un par série", len(sig) == 600 and len({s['series_id'] for s in sig}) == 600)
check("Agent 3", "Probabilités de rupture entre 0 et 1", all(0 <= s["p_stockout"] <= 1 for s in sig))
check("Agent 3", "Taux de service entre 0 et 1", all(0 <= s["fill_rate"] <= 1 for s in sig))
check("Agent 3", "Le scénario aggrave le risque par rapport au nominal",
      m3["mean_p_stockout"] >= m3["mean_p_stockout_baseline"]
      and m3["expected_lost_units"] >= m3["expected_lost_units_baseline"],
      f"P(rupture) {m3['mean_p_stockout_baseline']:.1%} -> {m3['mean_p_stockout']:.1%}")
dates = [s["stockout_date_p50"] for s in sig if s["stockout_date_p50"]]
start, end = p3["source"]["forecast_start"], p3["source"]["forecast_end"]
check("Agent 3", "Dates de rupture dans l'horizon de prévision",
      all(start <= d <= end for d in dates), f"{start} -> {end}, {len(dates)} dates")
check("Agent 3", "Répartition des niveaux de risque = 600 séries",
      sum(m3["risk_distribution"].values()) == 600, str(m3["risk_distribution"]))

# ------------------------------------------------------------------
print("\n3. Agent 3 — comportement attendu de la simulation (30 réplications)")
a3 = RuptureSimulatorAgent().initialize()
lost, fill = {}, {}
for sc in ("nominal", "ais", "ais_pire", "stress_7j"):
    q = a3.run(scenario=sc, n_runs=30, write=False)
    lost[sc] = q["metrics"]["expected_lost_units"]
    fill[sc] = q["metrics"]["portfolio_fill_rate"]
check("Simulation", "Scénario nominal : taux de service >= 98 %", fill["nominal"] >= 0.98, f"{fill['nominal']:.1%}")
check("Simulation", "Plus le retard est grave, plus les pertes augmentent",
      lost["nominal"] <= lost["ais"] <= lost["ais_pire"] <= lost["stress_7j"],
      " < ".join(f"{k} {v:.0f}" for k, v in lost.items()))
r1 = a3.run(scenario="ais", n_runs=30, write=False)["metrics"]["expected_lost_units"]
r2 = a3.run(scenario="ais", n_runs=30, write=False)["metrics"]["expected_lost_units"]
check("Simulation", "Résultats reproductibles (même graine, même résultat)", r1 == r2)

# ------------------------------------------------------------------
print("\n4. Agent 4 — cohérence des recommandations")
check("Agent 4", "Une recommandation par série analysée", len(recs) == s4["n_series_analysed"])
check("Agent 4", "Toutes les options du catalogue sont comparées",
      len(p4["strategy_comparison"]) == len(cfg4.OPTIONS), f"{len(p4['strategy_comparison'])} options")
check("Agent 4", "Les pertes attendues ne sont jamais plus élevées après action",
      s4["expected_lost_units_after"] <= s4["expected_lost_units_before"] + 1e-6,
      f"{s4['expected_lost_units_before']:.0f} -> {s4['expected_lost_units_after']:.0f}")
check("Agent 4", "Aucune série n'a un meilleur service avant qu'après",
      all(r["fill_rate_after"] >= r["fill_rate_before"] - 1e-9 for r in recs))
check("Agent 4", "gain = coût avant - coût après (pour chaque série)",
      all(abs(r["gain"] - (r["cost_before"] - r["cost_after"])) < 1e-3 for r in recs))
check("Agent 4", "Séries à la cible de service : après >= avant",
      s4["n_target_met_after"] >= s4["n_target_met_before"],
      f"{s4['n_target_met_before']} -> {s4['n_target_met_after']}")

# Cohérence Agent 3 <-> Agent 4 : « aucune action » doit redonner les résultats de l'Agent 3
run, scn = p3["source"]["run"], p3["source"]["scenario"]
delays = a3.delay_model.sample(scn["spec"], run["n_runs"], np.random.default_rng(run["seed"] + 1))
sigd = {s["series_id"]: s for s in sig}
ids = [sid for sid, s in sigd.items() if s["risk_level"] != "Faible"][:20]
idx = [i for i, sp in enumerate(a3.specs) if sp.series_id in ids]
ev = evaluate_options([a3.specs[i] for i in idx], idx, delays, a3.table, run["seed"],
                      scn.get("demand_multiplier", 1.0),
                      options=[o for o in cfg4.OPTIONS if o["id"] == "S0"])
diff = max(abs(r.p_stockout - sigd[r.series_id]["p_stockout"]) for r in ev.itertuples())
check("Agent 3 <-> 4", "Option « aucune action » de l'Agent 4 = résultats de l'Agent 3 (20 séries)",
      diff < 1e-5, f"écart max {diff:.2e}")

# ------------------------------------------------------------------
print("\n5. Résultats attendus par la fiche projet (section 9)")
by_name = {n: ok for _, n, ok, _ in RESULTS}
expected = [
    ("Prévoir la demande future des produits", "Agent 2 : 600 séries x 28 jours"),
    ("Détecter les perturbations susceptibles d'affecter l'approvisionnement", "Agent 1 : attentes au mouillage disponibles"),
    ("Générer des alertes en cas de risque de rupture", "Contrat JSON valide"),
    ("Simuler différents scénarios de perturbation", "Plus le retard est grave, plus les pertes augmentent"),
    ("Estimer les conséquences sur les niveaux de stock", "Le scénario aggrave le risque par rapport au nominal"),
    ("Comparer plusieurs stratégies de contingence", "Toutes les options du catalogue sont comparées"),
    ("Recommander automatiquement des actions", "Une recommandation par série analysée"),
]
for goal, proof in expected:
    ok = by_name.get(proof, False)
    print(f"  [{'OK' if ok else 'ÉCHEC'}] {goal}")

n_ok = sum(1 for r in RESULTS if r[2])
print(f"\nBilan : {n_ok}/{len(RESULTS)} contrôles réussis")
if n_ok < len(RESULTS):
    print("Des contrôles ont échoué : voir les lignes [ÉCHEC] ci-dessus.")
sys.exit(0 if n_ok == len(RESULTS) else 1)

"""Test d'acceptation : le projet atteint-il les objectifs de sa fiche descriptive ?

Chaque test vérifie un objectif de la fiche avec une PREUVE mesurable
(calcul indépendant, comparaison avec les données réelles, simulation de
contrôle...) et non la simple existence d'un fichier.

    Fiche, section 4  Objectifs spécifiques   -> tests  obj1 ... obj7
    Fiche, section 5  Architecture (4 agents) -> tests  architecture_*
    Fiche, section 7  Technologies            -> test   technologies_*
    Fiche, section 8  Méthodologie            -> tests  methodologie_*
    Fiche, section 9  Résultats attendus      -> tests  resultat_*

Prérequis : avoir exécuté les agents (outputs/agent1 ... outputs/agent4 présents).
Lancer depuis la racine du projet :

    python -m pytest tests/test_objectifs_projet.py -v

Durée : environ 3 minutes (simulations Monte-Carlo réduites à 30 réplications).
Le test de réalisme de la prévision (obj3) utilise data/m5/sales_train_evaluation.csv
et est ignoré si ce fichier est absent.
"""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.agent3 import config as cfg3
from src.agent3.agent import RuptureSimulatorAgent
from src.agent3.data_loading import load_agent1_signals, load_agent2_forecasts, reconcile_forecasts
from src.agent3.delay_model import DelayModel
from src.agent3.risk_metrics import classify_risk
from src.agent3.simulator import SeriesSpec, run_monte_carlo, simulate_run
from src.agent4 import config as cfg4
from src.agent4.agent import ContingencyOptimizerAgent

ROOT = Path(__file__).resolve().parents[1]
FAMILLES = {"S0", "S1", "S2", "S3", "S4"}


# ----------------------------------------------------------------------
# Outils et fixtures
# ----------------------------------------------------------------------
def lire_json(path, conseil):
    if not Path(path).exists():
        pytest.fail(f"Fichier manquant : {path}. {conseil}")
    return json.loads(Path(path).read_text(encoding="utf-8"))


def chaine(a3, n_runs=30, **kw):
    """Exécute Agent 3 puis Agent 4 (sans écrire de fichier)."""
    p3 = a3.run(n_runs=n_runs, write=False, **kw)
    p4 = ContingencyOptimizerAgent(upstream=a3).run(agent3_payload=p3, write=False)
    return p3, p4


@pytest.fixture(scope="module")
def p1():
    return load_agent1_signals()


@pytest.fixture(scope="module")
def prevision():
    return load_agent2_forecasts()          # (DataFrame par série, métadonnées)


@pytest.fixture(scope="module")
def p3():
    return lire_json(cfg3.AGENT3_SIGNALS_FILE, "Lancez : python -m src.agent3.agent")


@pytest.fixture(scope="module")
def p4():
    return lire_json(cfg4.AGENT4_RECOMMENDATIONS_FILE, "Lancez : python -m src.agent4.agent")


@pytest.fixture(scope="module")
def a3():
    return RuptureSimulatorAgent().initialize()


@pytest.fixture(scope="module")
def crise(a3):
    """Chaîne complète sous un retard de 7 jours."""
    return chaine(a3, delay_days=7)


@pytest.fixture(scope="module")
def scenario_ais(a3):
    return chaine(a3, scenario="ais")


def indicateur(p1, nom):
    return next(r["value"] for r in p1["risk_indicators"] if r["indicator"] == nom)


# ======================================================================
# SECTION 4 — OBJECTIFS SPÉCIFIQUES
# ======================================================================

# --- Objectif 1 : « Collecter et analyser les données externes relatives au transport maritime »
def test_obj1_collecte_et_analyse_des_donnees_maritimes(p1):
    src = p1["source"]
    assert src["dataset"] == "AIS"
    duree = pd.Timestamp(src["period_end"]) - pd.Timestamp(src["period_start"])
    assert duree >= pd.Timedelta(days=28), "moins d'un horizon de prévision de données AIS"

    assert len(p1["waiting_signals"]) > 0
    assert len(p1["congestion_signals"]) > 0
    assert len(p1["anomaly_signals"]) > 0
    categories = {s["waiting_category"] for s in p1["waiting_signals"]}
    assert categories == {"at_anchor", "moored", "low_speed_other_status"}
    assert indicateur(p1, "unique_vessels_observed") > 0


def test_obj1_les_durees_d_attente_correspondent_aux_horodatages(p1):
    """La durée analysée doit être celle mesurée entre le début et la fin réels."""
    w = pd.DataFrame(p1["waiting_signals"])
    ecart = ((pd.to_datetime(w["end_time"]) - pd.to_datetime(w["start_time"])).dt.total_seconds() / 60
             - w["estimated_duration"]).abs()
    assert (pd.to_datetime(w["end_time"]) > pd.to_datetime(w["start_time"])).all()
    assert ecart.max() < 1.0, f"écart max {ecart.max():.2f} min entre durée et horodatages"


# --- Objectif 2 : « Détecter les événements susceptibles de perturber l'approvisionnement »
def test_obj2_detection_des_attentes_prolongees_au_mouillage(p1):
    w = pd.DataFrame(p1["waiting_signals"])
    ancre = w[w["waiting_category"] == "at_anchor"]["estimated_duration"] / 60     # heures
    assert (ancre > 24).sum() >= 1, "aucune attente de plus de 24 h détectée"
    # l'indicateur publié par l'Agent 1 doit être juste (recalcul indépendant)
    assert ancre.median() == pytest.approx(indicateur(p1, "median_wait_hours_at_anchor"), abs=0.1)


def test_obj2_detection_de_la_congestion_portuaire(p1):
    c = pd.DataFrame(p1["congestion_signals"])
    seuil = indicateur(p1, "high_activity_threshold")
    assert c["high_activity"].sum() > 0, "aucune heure de forte activité détectée"
    assert (c.loc[c["high_activity"], "distinct_vessels"] >= seuil).all()
    assert (c.loc[~c["high_activity"], "distinct_vessels"] < seuil).all()
    assert c["high_activity"].sum() == indicateur(p1, "high_activity_hours")


def test_obj2_detection_d_anomalies_de_navigation_par_isolation_forest(p1):
    a = pd.DataFrame(p1["anomaly_signals"])
    ml = a[a["is_ml_anomaly"]]
    assert len(ml) > 0
    assert (ml["iforest_score"] < 0).all(), "une anomalie Isolation Forest doit avoir un score négatif"
    assert ml["detection_methods"].map(lambda m: "Isolation Forest" in m).all()
    assert 0 < indicateur(p1, "ml_anomaly_rate") < 0.2


# --- Objectif 3 : « Prévoir la demande future à partir des données historiques »
def test_obj3_prevision_complete_et_coherente(prevision):
    fc, meta = prevision
    md = meta["metadata"]
    assert fc["series_id"].nunique() == 600
    assert fc.groupby("series_id").size().eq(28).all()
    assert fc["predicted_sales"].ge(0).all() and np.isfinite(fc["predicted_sales"]).all()
    assert fc["date"].min() == pd.Timestamp(md["forecast_origin"]) + pd.Timedelta(days=1), \
        "la prévision doit commencer le lendemain de la dernière donnée connue"
    assert reconcile_forecasts(fc, meta) < 0.05


def test_obj3_la_prevision_est_realiste_par_rapport_a_l_historique(prevision):
    """Compare la prévision aux ventes RÉELLES des 28 derniers jours connus."""
    chemin = ROOT / "data" / "m5" / "sales_train_evaluation.csv"
    if not chemin.exists():
        pytest.skip("data/m5/sales_train_evaluation.csv absent : test de réalisme ignoré")
    fc, _ = prevision
    ventes = pd.read_csv(chemin)
    ids = fc["series_id"].unique()
    ventes = ventes[ventes["id"].isin(ids)].set_index("id").loc[ids]
    jours = [c for c in ventes.columns if c.startswith("d_")]
    reel = ventes[jours[-28:]].sum(axis=1)
    prevu = fc.groupby("series_id")["predicted_sales"].sum().loc[ids]

    assert 0.80 <= prevu.sum() / reel.sum() <= 1.25, "volume total prévu irréaliste"
    for cat in ventes["cat_id"].unique():
        m = (ventes["cat_id"] == cat).values
        assert 0.75 <= prevu[m].sum() / reel[m].sum() <= 1.30, f"catégorie {cat} irréaliste"
    assert np.corrcoef(prevu.values, reel.values)[0, 1] >= 0.90, "mauvais classement des produits"
    wape = np.abs(prevu.values - reel.values).sum() / reel.sum()
    assert wape <= 0.30, f"erreur de niveau par série trop élevée (WAPE {wape:.2f})"


# --- Objectif 4 : « Simuler l'évolution des stocks en fonction de la demande et des retards »
def test_obj4_le_simulateur_utilise_bien_simpy(monkeypatch):
    import src.agent3.simulator as sim
    appels = []
    reel = sim.simpy.Environment

    class Espion(reel):
        def __init__(self, *a, **k):
            appels.append(1)
            super().__init__(*a, **k)

    monkeypatch.setattr(sim.simpy, "Environment", Espion)
    spec = SeriesSpec("T", np.full(10, 2.0), 2.0, s=-1, S=-1, on_hand0=6,
                      pipeline_qty=10, pipeline_day=4.25, lead_time=7)
    simulate_run(spec, np.full(10, 2.0), delay=0.0)
    assert len(appels) == 1, "simulate_run doit créer un environnement SimPy"


def _cas_de_controle(demande_par_jour, retard):
    """Cas calculable à la main : aucune commande automatique (s = -1)."""
    spec = SeriesSpec("T", np.full(10, demande_par_jour), demande_par_jour, s=-1, S=-1,
                      on_hand0=6, pipeline_qty=10, pipeline_day=4.25, lead_time=7)
    return simulate_run(spec, np.full(10, demande_par_jour), delay=retard, record_path=True)


def test_obj4_le_stock_evolue_comme_le_calcul_manuel():
    """Stock 6, demande 2/j, livraison de 10 au jour 4,25 : trajectoire connue d'avance."""
    r = _cas_de_controle(2.0, retard=0.0)
    assert list(r["path"]) == [4, 2, 0, 0, 8, 6, 4, 2, 0, 0]
    assert r["first"] == 4 and r["lost"] == 4          # ruptures aux jours 4 et 10

    r = _cas_de_controle(2.0, retard=3.0)              # livraison repoussée au jour 7,25
    assert list(r["path"]) == [4, 2, 0, 0, 0, 0, 0, 8, 6, 4]
    assert r["first"] == 4 and r["lost"] == 8          # le retard coûte 4 unités de plus


def test_obj4_une_demande_plus_forte_avance_la_rupture():
    assert _cas_de_controle(3.0, 0.0)["first"] < _cas_de_controle(2.0, 0.0)["first"]


def test_obj4_les_retards_ais_de_l_agent1_alimentent_la_simulation(p1, a3):
    dm = DelayModel.from_agent1_payload(p1)
    assert dm.info["median_days"] * 24 == pytest.approx(indicateur(p1, "median_wait_hours_at_anchor"), abs=0.1)

    # Si les attentes AIS triplent, les retards simulés et les pertes augmentent
    p1_x3 = json.loads(json.dumps(p1))
    for s in p1_x3["waiting_signals"]:
        s["estimated_duration"] *= 3
    dm3 = DelayModel.from_agent1_payload(p1_x3)
    d1 = dm.sample("ais", 40, np.random.default_rng(1))
    d3 = dm3.sample("ais", 40, np.random.default_rng(1))
    assert d3.mean() == pytest.approx(3 * d1.mean(), rel=1e-6)
    pertes = lambda d: run_monte_carlo(a3.specs[:80], d, seed=3).summary["lost_units_mean"].sum()
    assert pertes(d3) > pertes(d1)


def test_obj4_les_previsions_de_l_agent2_alimentent_la_simulation(prevision, a3):
    fc, _ = prevision
    attendu = fc.groupby("series_id")["predicted_sales"].sum()
    simule = pd.Series({s.series_id: s.mu.sum() for s in a3.specs})
    assert np.allclose(simule.loc[attendu.index], attendu, atol=1e-6)

    retard = np.full(40, 3.0)
    base = run_monte_carlo(a3.specs[:80], retard, seed=3).summary["lost_units_mean"].sum()
    forte = run_monte_carlo(a3.specs[:80], retard, seed=3, demand_multiplier=1.5).summary["lost_units_mean"].sum()
    assert forte > base, "+50 % de demande doit augmenter les ruptures"


# --- Objectif 5 : « Évaluer les risques et anticiper les ruptures de stock »
def test_obj5_probabilites_niveaux_et_dates_de_rupture_coherents(p3):
    debut, fin = p3["source"]["forecast_start"], p3["source"]["forecast_end"]
    assert len(p3["stockout_signals"]) == 600
    for s in p3["stockout_signals"]:
        assert 0 <= s["p_stockout"] <= 1
        assert classify_risk(s["p_stockout"]) == s["risk_level"]
        if s["p_stockout"] == 0:
            assert s["stockout_date_p50"] is None
        else:
            d10, d50, d90 = s["stockout_date_p10"], s["stockout_date_p50"], s["stockout_date_p90"]
            assert debut <= d10 <= d50 <= d90 <= fin, f"dates incohérentes pour {s['series_id']}"
        assert s["p_stockout"] >= s["p_stockout_baseline"] - 1e-9 or s["risk_uplift"] <= 0.05


def test_obj5_les_probabilites_ne_dependent_pas_du_hasard(p3, a3):
    """Autre graine aléatoire : les probabilités doivent rester proches."""
    run = p3["source"]["run"]
    spec_scn = p3["source"]["scenario"]["spec"]
    delais = a3.delay_model.sample(spec_scn, 300, np.random.default_rng(999))
    idx = list(range(0, 600, 20))
    res = run_monte_carlo([a3.specs[i] for i in idx], delais, seed=999, series_index=idx).summary
    ref = {s["series_id"]: s["p_stockout"] for s in p3["stockout_signals"]}
    ecart = np.mean([abs(r.p_stockout - ref[r.series_id]) for r in res.itertuples()])
    assert ecart < 0.06, f"écart moyen {ecart:.3f} entre deux graines (n_runs={run['n_runs']})"


def test_obj5_les_alertes_se_declenchent_selon_le_risque(a3):
    calme = a3.run(scenario="nominal", n_runs=30, write=False)["metrics"]["risk_distribution"]
    crise = a3.run(delay_days=7, n_runs=30, write=False)["metrics"]["risk_distribution"]
    assert calme["Élevé"] + calme["Critique"] == 0, "fausses alertes sans perturbation"
    assert crise["Critique"] > 0 and crise["Élevé"] + crise["Critique"] >= 100, "alertes absentes en crise"


def test_obj5_les_consequences_financieres_sont_estimees(p3):
    for s in p3["stockout_signals"]:
        assert s["revenue_at_risk"] == pytest.approx(s["lost_units_mean"] * s["sell_price"], rel=1e-3, abs=1e-3)
    assert p3["metrics"]["expected_revenue_at_risk"] > 0
    assert p3["metrics"]["expected_lost_units"] > p3["metrics"]["expected_lost_units_baseline"]


# --- Objectif 6 : « Comparer différentes stratégies de gestion des risques »
def test_obj6_les_quatre_familles_de_strategies_sont_comparees(p4):
    comp = pd.DataFrame(p4["strategy_comparison"])
    assert set(comp["family"]) == FAMILLES
    assert comp["n_series"].nunique() == 1, "toutes les options doivent porter sur les mêmes produits"
    assert comp["cost_total"].round(3).nunique() >= 6, "les stratégies doivent donner des résultats différents"


def test_obj6_chaque_famille_reduit_les_pertes_en_cas_de_crise(crise):
    comp = pd.DataFrame(crise[1]["strategy_comparison"])
    sans_action = comp.loc[comp["family"] == "S0", "lost_units_mean"].iloc[0]
    for fam in ("S1", "S2", "S3", "S4"):
        meilleur = comp.loc[comp["family"] == fam, "lost_units_mean"].min()
        assert meilleur < sans_action, f"la famille {fam} n'améliore pas la situation en crise"


def test_obj6_comparaison_equitable_memes_aleas_que_l_agent3(crise):
    """L'option « aucune action » de l'Agent 4 doit redonner exactement l'Agent 3."""
    p3c, p4c = crise
    ref = {s["series_id"]: s for s in p3c["stockout_signals"]}
    for r in p4c["recommendations"]:
        assert r["fill_rate_before"] == pytest.approx(ref[r["series_id"]]["fill_rate"], abs=1e-5)
        assert r["p_stockout_before"] == pytest.approx(ref[r["series_id"]]["p_stockout"], abs=1e-5)


# --- Objectif 7 : « Recommander automatiquement les actions correctives les plus adaptées »
def test_obj7_chaque_produit_a_risque_recoit_une_recommandation(p3, p4):
    ordre = cfg3.RISK_ORDER
    a_risque = {s["series_id"] for s in p3["stockout_signals"]
                if ordre.index(s["risk_level"]) >= ordre.index(cfg4.AT_RISK_MIN_LEVEL)}
    assert {r["series_id"] for r in p4["recommendations"]} == a_risque


def test_obj7_l_action_recommandee_est_bien_la_meilleure(p4):
    """Recalcul indépendant : coût minimal parmi les options qui atteignent la cible de service."""
    ev = pd.read_csv(cfg4.OPTION_EVALUATIONS_FILE)
    cible = p4["source"]["service_target"]
    for r in p4["recommendations"]:
        g = ev[ev["series_id"] == r["series_id"]]
        choisi = g[g["option_id"] == r["recommended_option"]].iloc[0]
        base = g[g["option_id"] == "S0"].iloc[0]
        admissibles = g[g["fill_rate"] >= cible]
        if len(admissibles) == 0:
            assert choisi["fill_rate"] >= g["fill_rate"].max() - 1e-9, "cible inatteignable : il faut le meilleur service"
        elif r["recommended_option"] == "S0":
            assert admissibles["cost_total"].min() >= (1 - cfg4.MIN_RELATIVE_GAIN) * base["cost_total"] - 1e-6
        else:
            assert choisi["fill_rate"] >= cible
            assert choisi["cost_total"] <= admissibles["cost_total"].min() + 1e-6, \
                f"{r['series_id']} : une option moins chère atteint la cible"


def test_obj7_les_recommandations_s_adaptent_a_la_gravite_du_retard(crise, scenario_ais):
    """Plus le retard est grave, moins le stock de sécurité suffit et plus le fournisseur alternatif domine."""
    def part(p4_, famille):
        fam = p4_["summary"]["recommended_families"]
        return fam.get(famille, 0) / max(sum(fam.values()), 1)

    assert part(crise[1], "S1") < part(scenario_ais[1], "S1"), "le stock de sécurité doit reculer en crise"
    assert part(crise[1], "S2") > part(scenario_ais[1], "S2"), "le fournisseur alternatif doit progresser en crise"
    assert crise[1]["summary"]["strategy_spend"] / crise[1]["summary"]["n_series_analysed"] > \
        scenario_ais[1]["summary"]["strategy_spend"] / scenario_ais[1]["summary"]["n_series_analysed"], \
        "les actions doivent être plus coûteuses en crise"


# ======================================================================
# SECTION 9 — RÉSULTATS ATTENDUS (réduire risques, ruptures et coûts)
# ======================================================================
def test_resultat_les_recommandations_reduisent_risques_et_ruptures(p4, crise):
    for resume, recs in ((p4["summary"], p4["recommendations"]),
                         (crise[1]["summary"], crise[1]["recommendations"])):
        assert resume["expected_lost_units_after"] < resume["expected_lost_units_before"]
        assert resume["n_target_met_after"] > resume["n_target_met_before"]
        avant = np.mean([r["p_stockout_before"] for r in recs])
        apres = np.mean([r["p_stockout_after"] for r in recs])
        assert apres < avant


def test_resultat_les_recommandations_reduisent_les_couts_en_cas_de_crise(crise):
    resume = crise[1]["summary"]
    assert resume["net_gain"] > 0, "en crise, éviter les ruptures doit coûter moins que les subir"


def test_resultat_le_plan_optimise_coute_moins_que_le_fret_express_pour_tous(p4):
    ev = pd.read_csv(cfg4.OPTION_EVALUATIONS_FILE)
    ids = [r["series_id"] for r in p4["recommendations"]]
    express = ev[(ev["option_id"] == "S4_express") & ev["series_id"].isin(ids)]["cost_total"].sum()
    assert p4["summary"]["total_cost_after"] < express


# ======================================================================
# SECTION 5 — ARCHITECTURE : LES QUATRE AGENTS ET LEUR ORCHESTRATION
# ======================================================================
def test_architecture_les_quatre_agents_sont_identifies(p1, prevision, p3, p4):
    assert "collecteur_signaux_externes" in p1["agent_id"]
    assert "Prévisionniste-Demande" in prevision[1]["metadata"]["agent"]
    assert "simulateur_rupture" in p3["agent_id"]
    assert "optimiseur_contingence" in p4["agent_id"]


def test_architecture_les_agents_s_enchainent_dans_le_bon_ordre():
    from src.orchestrator.graph import build_graph, run_pipeline
    aretes = {(e.source, e.target) for e in build_graph().get_graph().edges}
    attendues = {("__start__", "agent1"), ("__start__", "agent2"), ("agent1", "agent3"),
                 ("agent2", "agent3"), ("agent3", "agent4"), ("agent4", "report")}
    assert attendues <= aretes

    sortie = run_pipeline(delay_days=7, n_runs=20, write=False)
    log = sortie["log"]
    pos = {k: next(i for i, m in enumerate(log) if m.startswith(k))
           for k in ("Agent 1", "Agent 2", "Agent 3", "Agent 4", "Rapport")}
    assert max(pos["Agent 1"], pos["Agent 2"]) < pos["Agent 3"] < pos["Agent 4"] < pos["Rapport"]
    assert sortie["agent4"] is not None and len(sortie["report"]) > 500


# ======================================================================
# SECTION 7 — TECHNOLOGIES ANNONCÉES
# ======================================================================
def test_technologies_annoncees_effectivement_utilisees():
    def code(chemin):
        return (ROOT / chemin).read_text(encoding="utf-8", errors="ignore")

    assert "IsolationForest(" in code("src/agent1/anomaly_detection.py")        # détection d'anomalies
    assert "simpy.Environment(" in code("src/agent3/simulator.py")              # simulation
    assert "StateGraph(" in code("src/orchestrator/graph.py")                   # orchestration
    assert "Flask(" in code("backend/app/__init__.py")                          # API
    package = json.loads(code("frontend/package.json"))["dependencies"]
    assert "react" in package and "recharts" in package                         # interface + visualisation
    assert re.search(r"RandomForest|XGB|sklearn", code("src/agent2/config.py")), "modèle ML de l'Agent 2"


# ======================================================================
# SECTION 8 — MÉTHODOLOGIE : INTERFACE ET LIVRABLES
# ======================================================================
def test_methodologie_l_api_permet_de_tester_differents_scenarios(monkeypatch, tmp_path):
    from backend.app import create_app
    from backend.app.config import Config

    monkeypatch.setattr(Config, "DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    client = create_app({"TESTING": True}).test_client()
    calme = client.post("/api/simulation/run", json={"scenario": "nominal", "n_runs": 20}).get_json()
    crise = client.post("/api/simulation/run", json={"scenario": "custom", "delay_days": 7, "n_runs": 20}).get_json()
    assert crise["metrics"]["expected_lost_units"] > 5 * calme["metrics"]["expected_lost_units"]
    reco = client.get("/api/recommendations?page_size=3").get_json()
    assert reco["items"] and reco["summary"]["n_series_with_action"] > 0


def test_methodologie_chaque_etape_a_un_livrable_execute_sans_erreur():
    notebooks = {
        "1. exploration/préparation des données": ["agent1_01_exploration_nettoyage_ais", "agent2_01_exploration_preparation_m5"],
        "2. modèle de prévision de la demande": ["agent2_02_modelisation_prevision_demande"],
        "3. agent de détection des perturbations": ["agent1_02_attentes_anomalies_congestion", "agent1_03_validation_generation_signaux"],
        "4. simulateur SimPy": ["agent3_01_preparation_entrees", "agent3_02_simulation_signaux_rupture"],
        "5. optimisation des stratégies": ["agent4_01_strategies_et_couts", "agent4_02_optimisation_recommandations"],
        "6. intégration et orchestration": ["integration_01_orchestration_langgraph"],
    }
    for etape, noms in notebooks.items():
        for nom in noms:
            chemin = ROOT / "notebooks" / f"{nom}.ipynb"
            assert chemin.exists(), f"étape {etape} : notebook manquant ({nom})"
            nb = json.loads(chemin.read_text(encoding="utf-8"))
            sorties = [o for c in nb["cells"] if c["cell_type"] == "code" for o in c.get("outputs", [])]
            assert sorties, f"{nom} : notebook non exécuté (aucune sortie)"
            assert not [o for o in sorties if o.get("output_type") == "error"], f"{nom} : contient une erreur"
    assert (ROOT / "backend" / "app" / "__init__.py").exists()                # 7. interface interactive
    assert (ROOT / "frontend" / "src" / "App.jsx").exists()

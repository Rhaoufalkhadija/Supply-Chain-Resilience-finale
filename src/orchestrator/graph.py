"""Graphe LangGraph reliant les quatre agents.

    START ─┬─> agent1 ─┐
           └─> agent2 ─┴─> agent3 ──(risque >= Modéré ?)──> agent4 ─> rapport ─> END
                                          └── non ────────────────────> rapport

Les agents 1 et 2 s'exécutent en parallèle. Par défaut ils sont CHARGÉS
depuis leurs contrats JSON déjà produits (leurs jeux de données bruts sont
volumineux) ; ``run_upstream=True`` relance l'Agent 1 depuis ses fichiers
intermédiaires.
"""

import logging
import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from src.agent3.agent import RuptureSimulatorAgent
from src.agent3.data_loading import load_agent1_signals
from src.agent4 import config as cfg4
from src.agent4.agent import ContingencyOptimizerAgent

logger = logging.getLogger(__name__)


class PipelineState(TypedDict, total=False):
    # paramètres du scénario
    scenario: str
    delay_days: Optional[float]
    demand_multiplier: float
    n_runs: int
    service_target: float
    run_upstream: bool
    refresh_agent2: bool
    write: bool
    # paramètres optionnels de l'Agent 3 (pilotés par l'application web)
    series_ids: Optional[List[str]]
    category: Optional[str]
    horizon_days: Optional[int]
    lead_time_days: Optional[float]
    coverage_days: Any
    initial_stock_units: Optional[Dict[str, float]]
    agent3_obj: Any            # instance déjà initialisée de l'Agent 3 (évite de recharger les données)
    # résultats
    agent1: Dict[str, Any]
    agent2: Dict[str, Any]
    agent3: Dict[str, Any]
    agent4: Optional[Dict[str, Any]]
    report: str
    log: Annotated[List[str], operator.add]   # fusion des journaux des branches parallèles


def _log(state, msg):
    """Retourne le(s) nouveau(x) message(s) ; le réducteur les concatène."""
    logger.info(msg)
    return [msg]


def node_agent1(state: PipelineState):
    if state.get("run_upstream"):
        from src.agent1.agent import run_agent1
        payload = run_agent1()
    else:
        payload = load_agent1_signals()
    m = payload["metrics"]
    return {"agent1": {"schema_version": payload["schema_version"],
                       "generated_at_utc": payload["generated_at_utc"],
                       "waiting_sequences": m["waiting_sequence_count"],
                       "congestion_hours": m["congestion_hour_count"],
                       "anomalies": m["anomaly_record_count"]},
            "log": _log(state, f"Agent 1 : {m['waiting_sequence_count']} séquences d'attente AIS chargées")}


def node_agent2(state: PipelineState):
    from src.agent3.data_loading import load_agent2_forecasts
    if state.get("refresh_agent2"):
        from src.agent2.agent import DemandForecastingAgent
        DemandForecastingAgent().run()          # nécessite le modèle entraîné
    fc, meta = load_agent2_forecasts()
    md = meta.get("metadata", {})
    return {"agent2": {"model": md.get("model"), "series": int(fc["series_id"].nunique()),
                       "horizon_days": md.get("forecast_horizon_days"),
                       "forecast_start": md.get("forecast_start")},
            "log": _log(state, f"Agent 2 : prévisions de {fc['series_id'].nunique()} séries chargées")}


# Un seul objet RuptureSimulatorAgent par exécution (évite de recharger les données)
_CACHE: Dict[str, Any] = {}


def node_agent3(state: PipelineState):
    agent = state.get("agent3_obj") or RuptureSimulatorAgent().initialize()
    _CACHE["agent3"] = agent
    delay = state.get("delay_days")
    payload = agent.run(scenario=None if delay is not None else state.get("scenario"),
                        delay_days=delay,
                        demand_multiplier=state.get("demand_multiplier", 1.0),
                        n_runs=state.get("n_runs"), write=state.get("write", True),
                        series_ids=state.get("series_ids"), category=state.get("category"),
                        horizon_days=state.get("horizon_days"),
                        lead_time_days=state.get("lead_time_days"),
                        coverage_days=state.get("coverage_days"),
                        initial_stock_units=state.get("initial_stock_units"))
    m = payload["metrics"]
    return {"agent3": payload,
            "log": _log(state, f"Agent 3 : taux de service {m['portfolio_fill_rate']:.1%}, "
                               f"distribution {m['risk_distribution']}")}


def route_after_agent3(state: PipelineState) -> str:
    dist = state["agent3"]["metrics"]["risk_distribution"]
    from src.agent3.config import RISK_ORDER
    rank = RISK_ORDER.index(cfg4.AT_RISK_MIN_LEVEL)
    n_risk = sum(dist.get(l, 0) for l in RISK_ORDER[rank:])
    return "agent4" if n_risk > 0 else "report"


def node_agent4(state: PipelineState):
    agent = ContingencyOptimizerAgent(upstream=state.get("agent3_obj") or _CACHE.get("agent3"))
    payload = agent.run(agent3_payload=state["agent3"],
                        service_target=state.get("service_target"),
                        write=state.get("write", True))
    s = payload["summary"]
    return {"agent4": payload,
            "log": _log(state, f"Agent 4 : {s['n_series_with_action']} actions recommandées sur "
                               f"{s['n_series_analysed']} séries analysées")}


def node_report(state: PipelineState):
    if state.get("agent4"):
        from src.agent4.reporting import build_report
        report = build_report(state["agent4"])
    else:
        report = "# Rapport\n\nAucune série à risque : aucune action corrective nécessaire.\n"
    return {"report": report, "log": _log(state, "Rapport final généré")}


def build_graph():
    g = StateGraph(PipelineState)
    g.add_node("agent1", node_agent1)
    g.add_node("agent2", node_agent2)
    g.add_node("agent3", node_agent3)
    g.add_node("agent4", node_agent4)
    g.add_node("report", node_report)
    g.add_edge(START, "agent1")
    g.add_edge(START, "agent2")
    g.add_edge(["agent1", "agent2"], "agent3")
    g.add_conditional_edges("agent3", route_after_agent3,
                            {"agent4": "agent4", "report": "report"})
    g.add_edge("agent4", "report")
    g.add_edge("report", END)
    return g.compile()


def run_pipeline(scenario="ais", delay_days=None, demand_multiplier=1.0, n_runs=200,
                 service_target=None, run_upstream=False, write=True):
    """Exécute le graphe complet et retourne l'état final."""
    graph = build_graph()
    state = {"scenario": scenario, "delay_days": delay_days,
             "demand_multiplier": demand_multiplier, "n_runs": n_runs,
             "run_upstream": run_upstream, "write": write, "log": []}
    if service_target is not None:
        state["service_target"] = service_target
    return graph.invoke(state)

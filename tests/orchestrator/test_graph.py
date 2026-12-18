"""Test du graphe LangGraph complet (réduit)."""

from src.orchestrator.graph import build_graph, node_report, route_after_agent3, run_pipeline


def test_graph_has_expected_nodes():
    nodes = set(build_graph().get_graph().nodes)
    assert {"agent1", "agent2", "agent3", "agent4", "report"} <= nodes


def test_pipeline_end_to_end_stress():
    out = run_pipeline(scenario="ais", delay_days=7, n_runs=20, write=False)
    assert out["agent4"] is not None
    assert len(out["log"]) == 5                      # 1 message par étape
    assert "Rapport de recommandations" in out["report"]


def test_routing_skips_agent4_when_no_risk():
    calm = {"agent3": {"metrics": {"risk_distribution":
            {"Faible": 600, "Modéré": 0, "Élevé": 0, "Critique": 0}}}}
    risky = {"agent3": {"metrics": {"risk_distribution":
             {"Faible": 590, "Modéré": 10, "Élevé": 0, "Critique": 0}}}}
    assert route_after_agent3(calm) == "report"
    assert route_after_agent3(risky) == "agent4"
    assert "Aucune série à risque" in node_report({"agent4": None, "log": []})["report"]

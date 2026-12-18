"""Verrou partagé : un seul traitement lourd des agents à la fois (agent Agent 3 partagé, cache LangGraph)."""
import threading

AGENT_RUN_LOCK = threading.RLock()

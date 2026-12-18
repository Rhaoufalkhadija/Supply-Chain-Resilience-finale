"""Pont Agent 1 -> retard de livraison.

Les signaux AIS donnent des durées d'attente observées de navires, pas des
retards logistiques officiels (limite déjà documentée par l'Agent 1). On
formule donc une HYPOTHÈSE explicite : le temps d'attente au mouillage
observé est représentatif du retard subi par les expéditions maritimes.
La distribution empirique de ces attentes est rééchantillonnée
(bootstrap) pour alimenter la simulation Monte-Carlo.
"""

from dataclasses import dataclass, field

import numpy as np

from src.agent3 import config as cfg


@dataclass
class DelayModel:
    """Distribution empirique des retards dérivée des signaux de l'Agent 1."""

    waits_days: np.ndarray
    congestion_uplift: float = 0.0
    category: str = cfg.AIS_DELAY_CATEGORY
    passthrough: float = cfg.AIS_PASSTHROUGH
    info: dict = field(default_factory=dict)

    # -- construction -------------------------------------------------
    @classmethod
    def from_agent1_payload(cls, payload, category=None):
        category = category or cfg.AIS_DELAY_CATEGORY
        waits = []
        for sig in payload["waiting_signals"]:
            if sig.get("waiting_category") != category:
                continue
            duration = sig.get("estimated_duration")
            unit = str(sig.get("duration_source_unit", ""))
            if duration is None:
                continue
            # L'Agent 1 exporte des minutes (estimated_duration_minutes).
            days = float(duration) / (1440.0 if "minute" in unit else 24.0)
            waits.append(days)
        if not waits:
            raise ValueError(f"Aucune attente AIS de catégorie '{category}'.")

        risk = {r["indicator"]: r["value"] for r in payload["risk_indicators"]}
        n_hours = payload["metrics"].get("congestion_hour_count") or 0
        high = risk.get("high_activity_hours", 0.0)
        uplift = (high / n_hours) if (n_hours and cfg.AIS_USE_CONGESTION_UPLIFT) else 0.0

        waits = np.sort(np.asarray(waits, dtype=float))
        info = {
            "n_waits": int(len(waits)),
            "median_days": float(np.median(waits)),
            "mean_days": float(waits.mean()),
            "p75_days": float(np.quantile(waits, 0.75)),
            "p90_days": float(np.quantile(waits, 0.90)),
            "max_days": float(waits.max()),
            "congestion_uplift": float(uplift),
        }
        return cls(waits_days=waits, congestion_uplift=float(uplift), info=info)

    # -- échantillonnage ----------------------------------------------
    def _scale(self):
        return self.passthrough * (1.0 + self.congestion_uplift)

    def sample(self, scenario, n_runs, rng):
        """Tire un retard (jours) par réplication selon le scénario."""
        spec = scenario if isinstance(scenario, dict) else cfg.SCENARIOS[scenario]
        kind = spec["kind"]
        if kind == "none":
            return np.zeros(n_runs)
        if kind == "fixed":
            return np.full(n_runs, float(spec["delay_days"]))
        if kind == "ais":
            pool = self.waits_days
        elif kind == "ais_tail":
            q = np.quantile(self.waits_days, spec.get("quantile", 0.75))
            pool = self.waits_days[self.waits_days >= q]
        else:
            raise ValueError(f"Type de scénario inconnu : {kind}")
        return rng.choice(pool, size=n_runs, replace=True) * self._scale()

    def describe(self, scenario):
        spec = scenario if isinstance(scenario, dict) else cfg.SCENARIOS[scenario]
        return {"scenario": spec.get("label", str(scenario)),
                "kind": spec["kind"], **self.info}

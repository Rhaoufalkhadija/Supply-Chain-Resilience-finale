"""Moteur de simulation à événements discrets (SimPy) de l'Agent 3.

Pour chaque série (produit x magasin) :
- la demande quotidienne est tirée d'une loi binomiale négative de moyenne
  égale à la prévision de l'Agent 2 ;
- le stock suit une politique (s, S) à revue quotidienne, ventes perdues ;
- une commande est déjà en transit à l'origine et subit le retard ;
- les commandes lancées pendant la fenêtre de perturbation subissent
  aussi le retard.

Le simulateur accepte une ``Intervention`` (stratégie de contingence) afin
que l'Agent 4 réutilise exactement le même moteur. Les nombres aléatoires
sont communs (CRN) : la même graine donne la même demande et les mêmes
retards, ce qui rend la comparaison de stratégies équitable.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import simpy

from src.agent3 import config as cfg


# ---------------------------------------------------------------------
# Structures
# ---------------------------------------------------------------------
@dataclass
class SeriesSpec:
    """Paramètres de simulation d'une série."""

    series_id: str
    mu: np.ndarray          # prévision journalière (T,)
    mu_bar: float
    s: float                # point de commande
    S: float                # niveau cible
    on_hand0: float
    pipeline_qty: float
    pipeline_day: float
    lead_time: float


@dataclass
class Intervention:
    """Stratégie de contingence exprimée en leviers de simulation."""

    policy_extra_days: float = 0.0      # relève s et S (jours de demande)
    pipeline_delay_factor: float = 1.0  # part du retard subie par la commande en transit
    pipeline_extra_days: float = 0.0    # durée ajoutée (détour)
    window_delay_factor: float = 1.0    # idem pour les commandes lancées pendant la perturbation
    window_extra_days: float = 0.0
    emergency_days: float = 0.0         # commande d'urgence immédiate (jours de demande)
    emergency_lead: float = 0.0
    emergency_delay_factor: float = 0.0


@dataclass
class MonteCarloResult:
    summary: pd.DataFrame      # une ligne par série
    lost: np.ndarray           # (n_series, n_runs) unités perdues
    demand: np.ndarray         # (n_series, n_runs) demande totale
    delays: np.ndarray         # (n_runs,) retard tiré (jours)
    paths: dict                # series_id -> (n_runs, T) stocks fin de jour


# ---------------------------------------------------------------------
# Construction des paramètres
# ---------------------------------------------------------------------
def build_specs(series_table, horizon=None, lead_time=None, coverage_days=None,
                on_hand_units=None):
    """Calcule la politique (s, S) nominale et l'état initial de chaque série.

    Paramètres optionnels (valeurs de config.py par défaut) :
    - ``horizon`` : nombre de jours simulés (<= horizon de prévision) ;
    - ``lead_time`` : délai nominal d'approvisionnement (jours) ;
    - ``coverage_days`` : couverture initiale en jours de demande (nombre ou
      dict catégorie -> jours) ;
    - ``on_hand_units`` : dict series_id -> stock initial en unités.
    """
    L0 = cfg.BASE_LEAD_TIME_DAYS if lead_time is None else float(lead_time)
    on_hand_units = on_hand_units or {}
    specs = []
    for row in series_table.itertuples(index=False):
        mu = np.asarray(row.mu, dtype=float)
        if horizon:
            mu = mu[:int(horizon)]
        mu_bar = float(row.mu_bar)
        var_d = mu_bar + mu_bar ** 2 / cfg.DEMAND_DISPERSION_K
        s = np.ceil(mu_bar * L0 + cfg.SERVICE_Z * np.sqrt(L0 * var_d))
        S = s + np.ceil(mu_bar * cfg.ORDER_CYCLE_DAYS)
        if isinstance(coverage_days, dict):
            cover = coverage_days.get(row.cat_id, cfg.DEFAULT_COVERAGE_DAYS)
        elif coverage_days is not None:
            cover = float(coverage_days)
        else:
            cover = cfg.INITIAL_COVERAGE_DAYS.get(row.cat_id, cfg.DEFAULT_COVERAGE_DAYS)
        on_hand0 = max(1.0, np.ceil(cover * mu_bar))
        if row.series_id in on_hand_units:
            on_hand0 = max(0.0, float(on_hand_units[row.series_id]))
        specs.append(SeriesSpec(
            series_id=row.series_id, mu=mu, mu_bar=mu_bar, s=float(s), S=float(S),
            on_hand0=float(on_hand0),
            pipeline_qty=float(max(S - on_hand0, 1.0)),
            pipeline_day=min(cfg.PIPELINE_ARRIVAL_DAY, float(L0)), lead_time=float(L0),
        ))
    return specs


def generate_demand(spec, index, n_runs, seed, multiplier=1.0):
    """Demande (n_runs, T) reproductible : dépend de (seed, index) seulement."""
    rng = np.random.default_rng([seed, index])
    k = cfg.DEMAND_DISPERSION_K
    mu = spec.mu * multiplier
    lam = rng.gamma(shape=k, scale=mu / k, size=(n_runs, len(mu)))
    return rng.poisson(lam).astype(float)


# ---------------------------------------------------------------------
# Une réplication SimPy
# ---------------------------------------------------------------------
def simulate_run(spec, demand, delay, iv=None, record_path=False,
                 window_days=None):
    """Simule T jours ; retourne un dictionnaire de résultats."""
    iv = iv or Intervention()
    window_days = cfg.DISRUPTION_WINDOW_DAYS if window_days is None else window_days
    T = len(demand)
    s = spec.s + iv.policy_extra_days * spec.mu_bar
    S = spec.S + iv.policy_extra_days * spec.mu_bar

    env = simpy.Environment()
    stock = simpy.Container(env, capacity=float("inf"), init=spec.on_hand0)
    st = {"on_order": 0.0, "lost": 0.0, "first": np.nan, "so_days": 0,
          "hold": 0.0, "win_units": 0.0, "em_units": 0.0}
    path = np.zeros(T) if record_path else None

    def shipment(qty, lead):
        yield env.timeout(lead)
        stock.put(qty)            # mise à jour immédiate du niveau
        st["on_order"] -= qty

    def launch(qty, lead):
        st["on_order"] += qty
        env.process(shipment(qty, lead))

    # Commande déjà en transit (touchée par la perturbation)
    launch(spec.pipeline_qty,
           spec.pipeline_day + delay * iv.pipeline_delay_factor
           + iv.pipeline_extra_days)

    # Commande d'urgence décidée à l'origine
    if iv.emergency_days > 0:
        q_em = float(np.ceil(iv.emergency_days * spec.mu_bar))
        st["em_units"] = q_em
        launch(q_em, iv.emergency_lead + delay * iv.emergency_delay_factor)

    def daily():
        for d in range(1, T + 1):
            yield env.timeout(0.5)                          # milieu de journée d (instant d - 0,5)
            dem = demand[d - 1]
            served = min(stock.level, dem)
            if served > 0:
                stock.get(served)
            if dem > served:
                st["lost"] += dem - served
                st["so_days"] += 1
                if np.isnan(st["first"]):
                    st["first"] = d
            yield env.timeout(0.5)                          # fin de journée d
            ip = stock.level + st["on_order"]
            if ip <= s:
                q = float(np.ceil(S - ip))
                if d <= window_days:
                    lead = (spec.lead_time + delay * iv.window_delay_factor
                            + iv.window_extra_days)
                    st["win_units"] += q
                else:
                    lead = spec.lead_time
                launch(q, lead)
            st["hold"] += stock.level
            if path is not None:
                path[d - 1] = stock.level

    env.process(daily())
    env.run()
    st["path"] = path
    return st


# ---------------------------------------------------------------------
# Monte-Carlo sur un ensemble de séries
# ---------------------------------------------------------------------
def run_monte_carlo(specs, delays, n_runs=None, seed=None, interventions=None,
                    demand_multiplier=1.0, series_index=None,
                    record_paths_for=(), window_days=None):
    """Exécute la simulation pour chaque série et chaque réplication.

    ``delays`` : tableau (n_runs,) de retards communs à toutes les séries
    (une perturbation par réplication). ``interventions`` : dict
    series_id -> Intervention (absent = aucune action).
    ``series_index`` : indices globaux des séries (pour garder la même
    demande lorsqu'on ne simule qu'un sous-ensemble).
    """
    seed = cfg.RANDOM_SEED if seed is None else seed
    delays = np.asarray(delays, dtype=float)
    n_runs = len(delays) if n_runs is None else n_runs
    interventions = interventions or {}
    series_index = list(series_index) if series_index is not None else list(range(len(specs)))
    T = len(specs[0].mu)

    lost = np.zeros((len(specs), n_runs))
    dem_tot = np.zeros((len(specs), n_runs))
    rows, paths = [], {}

    for i, spec in enumerate(specs):
        demand = generate_demand(spec, series_index[i], n_runs, seed, demand_multiplier)
        iv = interventions.get(spec.series_id)
        keep = spec.series_id in record_paths_for
        first = np.full(n_runs, np.nan)
        so_days = np.zeros(n_runs)
        hold = np.zeros(n_runs)
        win = np.zeros(n_runs)
        em_units = 0.0
        path_mat = np.zeros((n_runs, T)) if keep else None

        for r in range(n_runs):
            res = simulate_run(spec, demand[r], delays[r], iv,
                               record_path=keep, window_days=window_days)
            lost[i, r] = res["lost"]
            first[r] = res["first"]
            so_days[r] = res["so_days"]
            hold[r] = res["hold"]
            win[r] = res["win_units"]
            em_units = res["em_units"]
            if keep:
                path_mat[r] = res["path"]
        dem_tot[i] = demand.sum(axis=1)
        if keep:
            paths[spec.series_id] = path_mat

        stocked_out = ~np.isnan(first)
        rows.append({
            "series_id": spec.series_id,
            "demand_mean": dem_tot[i].mean(),
            "p_stockout": stocked_out.mean(),
            "lost_units_mean": lost[i].mean(),
            "lost_units_p90": np.quantile(lost[i], 0.9),
            "fill_rate": 1.0 - lost[i].sum() / max(dem_tot[i].sum(), 1e-9),
            "stockout_days_mean": so_days.mean(),
            "first_stockout_day_p10": np.nanquantile(first, 0.1) if stocked_out.any() else np.nan,
            "first_stockout_day_p50": np.nanquantile(first, 0.5) if stocked_out.any() else np.nan,
            "first_stockout_day_p90": np.nanquantile(first, 0.9) if stocked_out.any() else np.nan,
            "hold_unit_days_mean": hold.mean(),
            "window_units_mean": win.mean(),
            "emergency_units": em_units,
            "pipeline_units": spec.pipeline_qty,
        })

    return MonteCarloResult(summary=pd.DataFrame(rows), lost=lost, demand=dem_tot,
                            delays=delays, paths=paths)

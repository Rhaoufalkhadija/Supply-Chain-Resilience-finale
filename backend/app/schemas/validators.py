"""Validation des paramètres d'entrée API."""

from typing import Any, Dict, Optional


class ValidationError(ValueError):
    """Erreur de validation des paramètres de requête."""


def parse_positive_int(
    value: Any,
    name: str,
    default: int,
    min_val: int = 1,
    max_val: int = 1000,
) -> int:
    if value is None or value == "":
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Le paramètre '{name}' doit être un entier.") from exc
    if parsed < min_val or parsed > max_val:
        raise ValidationError(
            f"Le paramètre '{name}' doit être compris entre {min_val} et {max_val}."
        )
    return parsed


def parse_optional_float(
    value: Any,
    name: str,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Le paramètre '{name}' doit être un nombre.") from exc
    if min_val is not None and parsed < min_val:
        raise ValidationError(f"Le paramètre '{name}' doit être >= {min_val}.")
    if max_val is not None and parsed > max_val:
        raise ValidationError(f"Le paramètre '{name}' doit être <= {max_val}.")
    return parsed


def validate_simulation_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Le corps JSON de simulation est invalide.")

    allowed_scenarios = {"nominal", "ais", "ais_pire", "stress_7j", "custom"}
    scenario = str(data.get("scenario", "ais")).strip()
    if scenario not in allowed_scenarios:
        raise ValidationError(
            f"Scénario invalide '{scenario}'. Valeurs autorisées : {sorted(allowed_scenarios)}."
        )

    delay_days = parse_optional_float(data.get("delay_days"), "delay_days", min_val=0.0, max_val=90.0)
    if scenario == "custom" and delay_days is None:
        raise ValidationError("Un retard 'delay_days' est requis pour un scénario personnalisé.")

    cat_id = data.get("cat_id")
    if cat_id in ("", "ALL", None):
        cat_id = None
    else:
        cat_id = str(cat_id).strip().upper()
        if cat_id not in {"FOODS", "HOUSEHOLD", "HOBBIES"}:
            raise ValidationError("Catégorie invalide. Valeurs autorisées : FOODS, HOUSEHOLD, HOBBIES.")

    series_id = data.get("series_id")
    if series_id in ("", None):
        series_id = None
    else:
        series_id = str(series_id).strip()

    demand_multiplier = parse_optional_float(
        data.get("demand_multiplier", 1.0), "demand_multiplier", min_val=0.1, max_val=5.0
    )
    n_runs = parse_positive_int(data.get("n_runs", 200), "n_runs", default=200, min_val=20, max_val=500)

    initial_stock_override = parse_optional_float(
        data.get("initial_stock_override"), "initial_stock_override", min_val=0.0, max_val=100000.0
    )
    initial_coverage_days_override = parse_optional_float(
        data.get("initial_coverage_days_override"), "initial_coverage_days_override", min_val=0.0, max_val=60.0
    )

    return {
        "scenario": scenario,
        "delay_days": delay_days,
        "cat_id": cat_id,
        "series_id": series_id,
        "demand_multiplier": demand_multiplier if demand_multiplier is not None else 1.0,
        "n_runs": n_runs,
        "initial_stock_override": initial_stock_override,
        "initial_coverage_days_override": initial_coverage_days_override,
    }


def validate_workflow_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        data = {}
    allowed_scenarios = {"nominal", "ais", "ais_pire", "stress_7j"}
    scenario = str(data.get("scenario", "ais")).strip()
    delay_days = parse_optional_float(data.get("delay_days"), "delay_days", min_val=0.0, max_val=90.0)
    if delay_days is None and scenario not in allowed_scenarios:
        raise ValidationError(
            f"Scénario invalide '{scenario}'. Valeurs autorisées : {sorted(allowed_scenarios)}."
        )
    demand_multiplier = parse_optional_float(
        data.get("demand_multiplier", 1.0), "demand_multiplier", min_val=0.1, max_val=5.0
    )
    n_runs = parse_positive_int(data.get("n_runs", 200), "n_runs", default=200, min_val=20, max_val=500)
    service_target = parse_optional_float(
        data.get("service_target", 0.97), "service_target", min_val=0.5, max_val=0.999
    )
    run_upstream = bool(data.get("run_upstream", False))
    write = bool(data.get("write", False))
    return {
        "scenario": scenario if scenario in allowed_scenarios else "ais",
        "delay_days": delay_days,
        "demand_multiplier": demand_multiplier if demand_multiplier is not None else 1.0,
        "n_runs": n_runs,
        "service_target": service_target if service_target is not None else 0.97,
        "run_upstream": run_upstream,
        "write": write,
    }

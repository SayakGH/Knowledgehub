# from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "data" / "synthetic_db"


def _load_json(filename: str) -> dict[str, Any]:
    path = DB_DIR / filename
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


@tool
def get_claim_details(claim_id: str) -> dict[str, Any]:
    """Fetch a claim record by claim ID from the synthetic JSON claims database."""
    claims = _load_json("claims.json")
    claim = claims.get(claim_id)
    if claim is None:
        return {"ok": False, "error_code": "CLAIM_NOT_FOUND"}
    return {"ok": True, **claim}


@tool
def lookup_policy_coverage(
    policy_number: str,
    incident_date: str,
    damage_type: str,
) -> dict[str, Any]:
    """Evaluate policy coverage deterministically using synthetic policy JSON and Python rules."""
    try:
        incident = date.fromisoformat(incident_date)
    except ValueError:
        return {
            "ok": False,
            "error_code": "INVALID_INCIDENT_DATE",
            "explanation": "incident_date must use YYYY-MM-DD format."
        }

    policies = _load_json("policies.json")
    policy = policies.get(policy_number)
    if policy is None:
        return {
            "ok": False,
            "error_code": "POLICY_NOT_FOUND",
            "explanation": f"No synthetic policy record exists for {policy_number}."
        }

    active_from = date.fromisoformat(policy["active_from"])
    active_until = date.fromisoformat(policy["active_until"])
    active = active_from <= incident <= active_until

    checked_exclusions = list(policy.get("exclusions", []))
    clause_ids = []
    rule_ids = []

    if not active:
        result = "not_covered"
        rule_ids.append("POLICY_DATE_001")
        explanation = (
            f"Incident date {incident_date} is outside the policy period "
            f"({policy['active_from']} to {policy['active_until']})."
        )
    elif damage_type in policy.get("review_damage_types", []):
        result = "needs_review"
        rule_ids.append("COVERAGE_REVIEW_001")
        explanation = f"Damage type '{damage_type}' is configured for manual review."
    elif damage_type in policy.get("coverages", []):
        result = "covered"
        rule_ids.append("COVERAGE_MATCH_001")
        clause = policy.get("clauses", {}).get(damage_type)
        if clause:
            clause_ids.append(clause)
        explanation = f"Policy is active and damage type '{damage_type}' is listed in policy coverage."
    else:
        result = "not_covered"
        rule_ids.append("COVERAGE_MISSING_001")
        explanation = f"Damage type '{damage_type}' is not listed in the policy coverage."

    return {
        "ok": True,
        "policy_number": policy_number,
        "incident_date": incident_date,
        "policy_active_on_date": active,
        "coverage_result": result,
        "applicable_clause_ids": clause_ids,
        "exclusions_checked": checked_exclusions,
        "rule_ids": rule_ids,
        "explanation": explanation,
    }


@tool
def calculate_repair_estimate(
    damage_type: str,
    vehicle_type: str,
    severity: str,
) -> dict[str, Any]:
    """Calculate a repeatable repair estimate from the synthetic JSON rate card."""
    rate_card = _load_json("rate_card.json")
    damage = rate_card.get("damage_types", {}).get(damage_type)
    if damage is None:
        return {
            "ok": False,
            "error_code": "UNKNOWN_DAMAGE_TYPE",
            "supported_values": sorted(rate_card.get("damage_types", {}).keys())
        }

    vehicle_multiplier = rate_card.get("vehicle_multipliers", {}).get(vehicle_type)
    if vehicle_multiplier is None:
        return {
            "ok": False,
            "error_code": "UNKNOWN_VEHICLE_TYPE",
            "supported_values": sorted(rate_card.get("vehicle_multipliers", {}).keys())
        }

    severity_multiplier = rate_card.get("severity_multipliers", {}).get(severity)
    if severity_multiplier is None:
        return {
            "ok": False,
            "error_code": "UNKNOWN_SEVERITY",
            "supported_values": sorted(rate_card.get("severity_multipliers", {}).keys())
        }

    multiplier = vehicle_multiplier * severity_multiplier
    parts = [
        {
            "name": part["name"],
            "base_amount": round(part["base_cost"], 2),
            "multiplier": round(multiplier, 4),
            "amount": round(part["base_cost"] * multiplier, 2),
        }
        for part in damage["parts"]
    ]
    parts_total = round(sum(item["amount"] for item in parts), 2)

    labour_base = damage["labour_hours"] * damage["hourly_rate"]
    labour_total = round(labour_base * multiplier, 2)
    materials_total = round(damage.get("materials", 0) * multiplier, 2)
    subtotal = round(parts_total + labour_total + materials_total, 2)

    tax_config = rate_card.get("tax", {"enabled": False})
    tax_rate = tax_config.get("rate", 0) if tax_config.get("enabled") else 0
    tax_amount = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax_amount, 2)

    return {
        "ok": True,
        "damage_type": damage_type,
        "vehicle_type": vehicle_type,
        "severity": severity,
        "line_items": [
            {"category": "parts", "description": "Parts and components", "amount": parts_total},
            {"category": "labour", "description": f"Labour ({damage['labour_hours']} hours)", "amount": labour_total},
            {"category": "materials", "description": "Consumables and materials", "amount": materials_total},
        ],
        "parts": parts,
        "labour": {
            "hours": damage["labour_hours"],
            "hourly_rate": damage["hourly_rate"],
            "base_amount": round(labour_base, 2),
            "amount": labour_total,
        },
        "subtotal": subtotal,
        "tax": {
            "enabled": bool(tax_config.get("enabled")),
            "label": tax_config.get("label", "Tax"),
            "rate": tax_rate,
            "amount": tax_amount,
        },
        "total": total,
        "currency": rate_card["currency"],
        "assumptions": [
            "All amounts are synthetic demonstration values, not a workshop quotation.",
            "Vehicle and severity multipliers are applied to parts, labour and materials.",
            "Tax is calculated on the subtotal using the rate configured in rate_card.json.",
            "No depreciation, salvage, deductible, policy limit or betterment adjustment is applied."
        ]
    }


TOOLS = [
    get_claim_details,
    lookup_policy_coverage,
    calculate_repair_estimate,
]

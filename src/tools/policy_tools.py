import json
from datetime import date
from pathlib import Path
from typing import Any

from langchain_core.tools import tool


PROJECT_DIR = Path(__file__).resolve().parents[2]
DB_DIR = PROJECT_DIR / "data" / "synthetic_db"


def _load_json(filename: str) -> Any:
    with (DB_DIR / filename).open("r", encoding="utf-8") as file:
        return json.load(file)


def _find_record(records, key, value):
    return next(
        (record for record in records if record.get(key) == value),
        None
    )

@tool
def get_claim_details(claim_id: str) -> dict[str, Any]:
    """Fetch claim details using the claim ID."""

    claims = _load_json("claims.json")

    for claim in claims:
        if claim["claim_id"] == claim_id:
            return {"ok": True, **claim}

    return {
        "ok": False,
        "error_code": "CLAIM_NOT_FOUND"
    }


@tool
def lookup_policy_coverage(
    policy_number: str,
    incident_date: str,
    damage_type: str,
    own_vehicle_damage: bool = True,
    accidental_damage: bool | None = None
) -> dict[str, Any]:
    """Evaluate preliminary coverage using deterministic training rules."""

    policies = _load_json("policies.json")
    coverage_rules = _load_json("coverage_rules.json")

    policy = _find_record(
        policies, "policy_number", policy_number
    )

    if policy is None:
        return {"ok": False, "error_code": "POLICY_NOT_FOUND"}

    try:
        incident = date.fromisoformat(incident_date)
    except ValueError:
        return {"ok": False, "error_code": "INVALID_INCIDENT_DATE"}

    effective = date.fromisoformat(policy["effective_date"])
    expiry = date.fromisoformat(policy["expiry_date"])

    cancellation = policy.get("cancelled_effective_date")

    outside_period = not (effective <= incident <= expiry)

    cancelled = (
        cancellation is not None
        and incident >= date.fromisoformat(cancellation)
    )

    active = not outside_period and not cancelled

    policy_type = policy["policy_type"]

    body_damage = [
        "front_bumper",
        "rear_bumper",
        "windscreen",
        "rear_door",
        "side_mirror",
        "front_fender"
    ]

    rule_id = None

    if outside_period:
        rule_id = "PERIOD-001"

    elif cancelled:
        rule_id = "CANCEL-001"

    elif policy_type == "third_party_only" and own_vehicle_damage:
        rule_id = "TP-OWN-001"

    elif damage_type == "wear_and_tear":
        rule_id = "WEAR-001"

    elif damage_type == "engine_failure" and accidental_damage is False:
        rule_id = "WEAR-001"

    elif policy_type == "comprehensive":

        if damage_type == "theft":
            rule_id = "THEFT-001"

        elif damage_type == "fire_damage":
            rule_id = "FIRE-001"

        elif damage_type in body_damage and accidental_damage is True:
            rule_id = "OD-ACC-001"

    rule = _find_record(
        coverage_rules["rules"], "rule_id", rule_id
    )

    if rule is None:
        result = "needs_review"
        explanation = "Unmatched or ambiguous coverage condition."
    else:
        result = rule["result"]
        explanation = rule["reason"]

    return {
        "ok": True,
        "policy_number": policy_number,
        "policy_type": policy_type,
        "document_id": policy["document_id"],
        "incident_date": incident_date,
        "policy_active_on_date": active,
        "coverage_result": result,
        "rule_set_id": coverage_rules["rule_set_id"],
        "rule_ids": [rule_id] if rule else [],
        "explanation": explanation,
        "insured_declared_value": policy["insured_declared_value"],
        "deductible_inr": policy["deductible_inr"],
        "applicable_clause_ids": [],
        "exclusions_checked": []
    }


@tool
def calculate_repair_estimate(
    damage_type: str,
    vehicle_type: str,
    severity: str
) -> dict[str, Any]:
    """Calculate an indicative repair estimate using the rate card."""

    rate_card = _load_json("rate_card.json")

    damage = rate_card["damage_types"].get(damage_type)
    labour_rate = rate_card["labour_rate_per_hour"].get(vehicle_type)
    multiplier = rate_card["severity_multiplier"].get(severity)

    if damage is None:
        return {"ok": False, "error_code": "UNKNOWN_DAMAGE_TYPE"}

    if labour_rate is None:
        return {"ok": False, "error_code": "UNKNOWN_VEHICLE_TYPE"}

    if multiplier is None:
        return {"ok": False, "error_code": "UNKNOWN_SEVERITY"}

    if damage_type == "theft":
        return {
            "ok": False,
            "error_code": "REPAIR_ESTIMATE_NOT_APPLICABLE"
        }

    parts = round(
        sum(damage["parts"].values()) * multiplier, 2
    )

    labour = round(
        damage["labour_hours"] * labour_rate * multiplier, 2
    )

    subtotal = round(parts + labour, 2)

    tax_rate = rate_card["tax_rate"]
    tax = round(subtotal * tax_rate, 2)

    return {
        "ok": True,
        "rate_card_id": rate_card["rate_card_id"],
        "damage_type": damage_type,
        "vehicle_type": vehicle_type,
        "severity": severity,
        "currency": rate_card["currency"],
        "line_items": [
            {"category": "parts", "amount": parts},
            {"category": "labour", "amount": labour}
        ],
        "subtotal": subtotal,
        "tax": {
            "rate": tax_rate,
            "amount": tax
        },
        "total": round(subtotal + tax, 2),
        "assumptions": [
            rate_card["calculation_note"],
            "Severity multiplier applied to parts and labour.",
            "No deductible or depreciation adjustment.",
            "Diagnostic and inspection allowances are not full repair costs."
        ]
    }


TOOLS = [
    get_claim_details,
    lookup_policy_coverage,
    calculate_repair_estimate,
]

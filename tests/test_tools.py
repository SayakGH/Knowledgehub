import unittest

from src.tools.policy_tools import TOOLS


def test_claim_details():
    claim = TOOLS[0].invoke({"claim_id": "CLM-1004"})

    assert claim["ok"] is True
    assert claim["claim_id"] == "CLM-1004"


def test_policy_coverage():
    coverage = TOOLS[1].invoke({
        "policy_number": "POLICY-5004",
        "incident_date": "2026-10-18",
        "damage_type": "front_bumper",
        "own_vehicle_damage": True,
        "accidental_damage": True,
    })

    assert coverage["ok"] is True
    assert coverage["policy_active_on_date"] is True
    assert coverage["coverage_result"] == "needs_review"
    assert coverage["rule_ids"] == ["OD-ACC-001"]


def test_repair_estimate():
    input_data = {
        "damage_type": "front_bumper",
        "vehicle_type": "hatchback",
        "severity": "moderate",
    }

    estimate_a = TOOLS[2].invoke(input_data)
    estimate_b = TOOLS[2].invoke(input_data)

    assert estimate_a["ok"] is True
    assert estimate_b["ok"] is True
    assert estimate_a["total"] == estimate_b["total"]
    assert estimate_a["total"] > 0


class PolicyToolTests(unittest.TestCase):
    def test_claim_details(self):
        test_claim_details()

    def test_policy_coverage(self):
        test_policy_coverage()

    def test_repair_estimate(self):
        test_repair_estimate()

from src.tools.policy_tools import TOOLS


def test_claim_details():
    claim = TOOLS[0].invoke({
        "claim_id": "CLM-1004"
    })

    assert claim["ok"] is True
    print("Claim details test passed.")


def test_policy_coverage():
    coverage = TOOLS[1].invoke({
        "policy_number": "POLICY-5004",
        "incident_date": "2026-10-18",
        "damage_type": "front_bumper",
        "own_vehicle_damage": True,
        "accidental_damage": True,
    })

    assert coverage["ok"] is True

    assert coverage["coverage_result"] == "needs_review", (
        f"Expected covered, got: {coverage['coverage_result']}"
    )

    print("Policy coverage test passed.")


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

    print("Repair estimate test passed.")
    print(
        "Estimate total:",
        estimate_a["currency"],
        estimate_a["total"]
    )


if __name__ == "__main__":
    test_claim_details()
    test_policy_coverage()
    test_repair_estimate()

    print("\nAll smoke tests passed successfully!")
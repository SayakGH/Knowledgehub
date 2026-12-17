from unittest.mock import Mock

import pytest

from src.workflow import specialist
from src.workflow.nodes import prepare_preliminary_report
from src.schemas.specialist import EvidenceSpecialistOutput


@pytest.fixture
def evidence():
    return {
        "evidence_id": "EVIDENCE-1",
        "content": "Damage photographs are required.",
        "metadata": {
            "document_id": "SOP-002",
            "source": "sops/evidence.pdf",
            "version": "1.0",
            "page": 0,
        },
    }


def test_evidence_analysis_success(monkeypatch, evidence):
    monkeypatch.setattr(specialist, "retrieve_evidence", lambda _: {
        "context": evidence["content"], "retrieved_evidence": [evidence]
    })
    analysis = EvidenceSpecialistOutput(
        summary="Photographs required.",
        findings=["Damage must be documented."],
        missing_information=["damage_photos"],
        citations=["EVIDENCE-1"],
        requires_manual_review=True,
    )
    llm = Mock()
    llm.with_structured_output.return_value.invoke.return_value = analysis
    monkeypatch.setattr(specialist, "get_llm", lambda: llm)

    result = specialist.evidence_specialist({"claim": {}})

    assert result["evidence_analysis"] == analysis.model_dump()
    assert result["retrieved_evidence"] == [evidence]
    assert result["audit_log"][0]["event"] == "evidence_specialist_completed"


@pytest.mark.parametrize("failure_stage", ["setup", "invoke"])
def test_evidence_analysis_failure(monkeypatch, evidence, failure_stage):
    monkeypatch.setattr(specialist, "retrieve_evidence", lambda _: {
        "context": evidence["content"], "retrieved_evidence": [evidence]
    })
    llm = Mock()
    if failure_stage == "setup":
        monkeypatch.setattr(specialist, "get_llm", Mock(side_effect=RuntimeError("Unavailable")))
    else:
        llm.with_structured_output.return_value.invoke.side_effect = RuntimeError("Unavailable")
        monkeypatch.setattr(specialist, "get_llm", lambda: llm)

    result = specialist.evidence_specialist({"claim": {}})

    assert result["evidence_analysis"]["requires_manual_review"] is True
    assert result["retrieved_evidence"] == [evidence]
    assert result["audit_log"][0]["event"] == "evidence_specialist_fallback"


def test_report_combines_gaps_and_preserves_cited_passages(evidence):
    result = prepare_preliminary_report({
        "assessment_id": "assessment-1",
        "workflow_type": "dispute",
        "claim": {
            "policy_number": "POLICY-5004",
            "incident_date": "2026-10-18",
            "damage_type": "front_bumper",
            "vehicle_type": "hatchback",
            "severity": "moderate",
            "evidence_missing": ["police_report"],
        },
        "policy_result": {"coverage_result": "needs_review"},
        "retrieved_evidence": [evidence],
        "missing_information": ["inspection"],
        "evidence_analysis": {
            "missing_information": ["damage_photos", "police_report"],
            "citations": ["EVIDENCE-1"],
        },
        "dispute_analysis": {"missing_information": ["workshop_quote"]},
    })

    report = result["preliminary_report"]
    assert report["missing_information"] == [
        "inspection", "police_report", "damage_photos", "workshop_quote"
    ]
    assert result["missing_information"] == report["missing_information"]
    assert report["recommendation"] == "request_more_information"
    assert report["supporting_evidence"] == [evidence]
    assert report["evidence_specialist_analysis"]["citations"] == [evidence["evidence_id"]]


def test_report_handles_missing_analysis():
    result = prepare_preliminary_report({
        "assessment_id": "assessment-1",
        "claim": {},
        "evidence_analysis": None,
    })

    assert "supporting_evidence" in result["missing_information"]
    assert result["preliminary_report"]["supporting_evidence"] == []

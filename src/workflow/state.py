from typing import Any, TypedDict, Annotated,Literal
from operator import add


class AssessmentState(TypedDict, total=False):
    claim_id: str
    assessment_id: str

    claim: dict[str, Any]
    policy_result: dict[str, Any]
    retrieved_evidence: list[dict[str, Any]]
    estimate: dict[str, Any]

    preliminary_report: dict[str, Any]

    missing_information: list[str]
    errors: Annotated[list[str], add]

    status: str

    policy_findings: dict[str, Any]
    evidence_findings: dict[str, Any]

    review_id: str
    review_request: dict[str, Any]
    human_decision: dict[str, Any]

    review_history: Annotated[list[dict[str, Any]], add]

    workflow_type: Literal["claim", "dispute"]
    next_node: str
    completed_workers: Annotated[list[str], add]

    dispute_reason: str
    dispute_findings: dict[str, Any]

    evidence_analysis: dict[str, Any]

    dispute_analysis: dict[str, Any]

    final_report: dict[str, Any]
    final_recommendation: str

    audit_log: Annotated[list[dict[str, Any]], add]

    requested_information: list[str]

    submitted_information: list[str]

    information_history: Annotated[list[dict[str, Any]], add]

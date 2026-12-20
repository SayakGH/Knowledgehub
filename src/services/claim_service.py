"""API-facing operations around the existing checkpointed assessment graph."""

import logging
from uuid import uuid4

from langgraph.types import Command

from src.schemas.claim_schema import (
    AssessmentAuditResponse,
    AssessmentCreate,
    AssessmentResponse,
    ReviewSubmission,
    InformationSubmission,
)
from src.tools.policy_tools import get_claim_details
from src.workflow.graph import assessment_graph

logger = logging.getLogger("uvicorn.error")


class ClaimNotFound(Exception):
    pass


class AssessmentNotFound(Exception):
    pass


class ReviewConflict(Exception):
    pass


def get_claim(claim_id: str) -> dict:
    result = get_claim_details.invoke({"claim_id": claim_id})
    if not result.get("ok"):
        raise ClaimNotFound(claim_id)
    return {key: value for key, value in result.items() if key != "ok"}


def _config(assessment_id: str) -> dict:
    return {"configurable": {"thread_id": assessment_id}}


def _read_assessment(assessment_id: str) -> AssessmentResponse:

    snapshot = assessment_graph.get_state(
        _config(assessment_id)
    )

    values = snapshot.values or {}

    if not values.get("assessment_id"):
        raise AssessmentNotFound(assessment_id)

    pending = (
        values.get("status") == "pending_human_review"
        and "human_review" in snapshot.next
    )

    awaiting_information = (
        values.get("status") == "awaiting_information"
        and "collect_information" in snapshot.next
    )

    next_action = None
    if pending:
        next_action = "submit_review"
    elif awaiting_information:
        next_action = "submit_information"

    evidence = values.get("retrieved_evidence", [])

    return AssessmentResponse(
        assessment_id=values["assessment_id"],
        claim_id=values["claim_id"],
        workflow_type=values.get("workflow_type", "claim"),
        status=values.get("status", "unknown"),
        preliminary_report=values.get("preliminary_report"),
        review_request=values.get("review_request"),
        final_report=values.get("final_report"),
        errors=values.get("errors", []),
        next_action=next_action,
        requested_information=values.get("requested_information", []),
        submitted_information=list(values.get("submitted_information") or []),

        evidence_retrieval=(
            "available" if evidence else "unavailable"
        )
    )


def get_assessment(assessment_id: str) -> AssessmentResponse:
    return _read_assessment(assessment_id)


def get_assessment_audit(assessment_id: str) -> AssessmentAuditResponse:
    snapshot = assessment_graph.get_state(_config(assessment_id))
    values = snapshot.values or {}
    if not values.get("assessment_id"):
        raise AssessmentNotFound(assessment_id)
    return AssessmentAuditResponse(
        assessment_id=values["assessment_id"],
        claim_id=values["claim_id"],
        status=values.get("status", "unknown"),
        audit_log=values.get("audit_log", []),
        review_history=values.get("review_history", []),
        information_history=values.get("information_history", []),
    )


def start_assessment(claim_id: str, request: AssessmentCreate) -> AssessmentResponse:
    logger.info("Assessment requested for claim %s", claim_id)
    get_claim(claim_id)
    assessment_id = str(uuid4())
    initial_state = {
        "claim_id": claim_id,
        "assessment_id": assessment_id,
        "workflow_type": request.workflow_type,
        "dispute_reason": request.dispute_reason or "",
        "status": "processing",
        "errors": [],
        "missing_information": [],
        "completed_workers": [],
        "review_history": [],
        "audit_log": [],
        "requested_information": [],
        "submitted_information": [],
        "information_history": [],
    }
    logger.info("Assessment %s: starting workflow", assessment_id)
    assessment_graph.invoke(initial_state, config=_config(assessment_id))
    logger.info("Assessment %s: workflow returned; reading checkpoint", assessment_id)
    return _read_assessment(assessment_id)


def submit_review(assessment_id: str, decision: ReviewSubmission) -> AssessmentResponse:
    current = _read_assessment(assessment_id)
    snapshot = assessment_graph.get_state(_config(assessment_id))
    if current.next_action != "submit_review" or "human_review" not in snapshot.next:
        raise ReviewConflict("Assessment is not awaiting human review")
    if not current.review_request or decision.review_id != current.review_request.get("review_id"):
        raise ReviewConflict("Review ID does not match the pending review")
    assessment_graph.invoke(Command(resume=decision.model_dump()), config=_config(assessment_id))
    return _read_assessment(assessment_id)


def submit_information(
    assessment_id: str,
    request: InformationSubmission
) -> AssessmentResponse:

    current = _read_assessment(assessment_id)

    if current.next_action != "submit_information":
        raise ReviewConflict("Assessment is not awaiting information")

    review = current.review_request or {}

    if request.review_id != review.get("review_id"):
        raise ReviewConflict("Review ID does not match the pending request")

    required = set(current.requested_information)
    submitted = set(request.information)

    if not submitted.issubset(required):
        raise ValueError(
            f"Submit at least one requested item; "
            f"unexpected: {sorted(submitted - required)}"
        )

    assessment_graph.invoke(
        Command(resume=request.model_dump()),
        config=_config(assessment_id)
    )

    return _read_assessment(assessment_id)

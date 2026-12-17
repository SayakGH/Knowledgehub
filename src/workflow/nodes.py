from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5
from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from langgraph.types import interrupt

from src.workflow.state import AssessmentState

from src.tools.policy_tools import (
    get_claim_details,
    lookup_policy_coverage,
    calculate_repair_estimate
)

from src.schemas.review import ReviewDecision

from src.services.retriever import SyncRetrievalService

from datetime import datetime, timezone

def audit_event(event: str) -> dict:
    return {
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

def load_claim(state: AssessmentState) -> AssessmentState:
    claim_id = state.get("claim_id")

    if not claim_id:
        raise ValueError("claim_id is required in AssesmentState")

    claim_details = get_claim_details.invoke({
        "claim_id": claim_id
    })

    if not claim_details.get("ok"):
        return {"errors":[claim_details.get("error_code")]}

    claim_details.pop("ok", None)

    return {"claim": claim_details,"errors":[]}


def check_policy(state: AssessmentState) -> AssessmentState:
    claim = state.get("claim")

    if not claim:
        return {"errors": ["CLAIM_DETAILS_MISSING"]}

    required_fields = [
        "policy_number",
        "incident_date",
        "damage_type"
    ]

    missing_fields = [
        field for field in required_fields
        if not claim.get(field)
    ]

    if missing_fields:
        return {
            "errors": [
                f"MISSING_FIELD: {field}"
                for field in missing_fields
            ]
        }

    policy_result = lookup_policy_coverage.invoke({
        "policy_number": claim["policy_number"],
        "incident_date": claim["incident_date"],
        "damage_type": claim["damage_type"]
    })

    if not policy_result.get("ok"):
        return {
            "errors": [policy_result.get("error_code")]
        }

    policy_result.pop("ok", None)

    return {
        "policy_result": policy_result,
        "errors": []
    }


# def retrieve_evidence(state:AssessmentState) -> AssessmentState:
#     # Placeholder for evidence retrieval logic
#     # This function should implement the logic to retrieve evidence based on the claim details
#     # For now, it returns an empty list of retrieved evidence
#     return {"retrieved_evidence": []}


def retrieve_evidence(
    state: AssessmentState
) -> AssessmentState:

    claim = state.get("claim", {})
    policy = state.get("policy_result", {})

    if not claim:
        return {"errors": ["CLAIM_DETAILS_MISSING"]}

    query = (
        f"Insurance coverage, exclusions, claim evidence "
        f"requirements and assessment procedures.\n"
        f"Policy type: {policy.get('policy_type', '')}\n"
        f"Policy document: {policy.get('document_id', '')}\n"
        f"Damage type: {claim.get('damage_type', '')}\n"
        f"Vehicle type: {claim.get('vehicle_type', '')}\n"
        f"Severity: {claim.get('severity', '')}\n"
        f"Incident: {claim.get('reported_description', '')}\n"
        f"Missing evidence: {claim.get('evidence_missing', [])}"
    )

    retriever = SyncRetrievalService()

    documents = retriever.retrieve(
        query=query,
        top_k=5
    )

    if not documents:
        return {
            "retrieved_evidence": [],
            "context": "",
            "evidence_findings": {
                "evidence_available": False,
                "total_documents": 0
            },
            "errors": ["EVIDENCE_NOT_FOUND"]
        }

    evidence = [
        {
            "evidence_id": f"EVIDENCE-{index + 1}",
            "content": doc.page_content,
            "metadata": doc.metadata
        }
        for index, doc in enumerate(documents)
    ]

    context = "\n\n".join(
        f"[{item['evidence_id']}]\n"
        f"Document: {item['metadata'].get('document_id', 'Unknown')}\n"
        f"Source: {item['metadata'].get('source', 'Unknown')}\n"
        f"Page: {item['metadata'].get('page', 'Unknown')}\n"
        f"{item['content']}"
        for item in evidence
    )

    return {
        "retrieved_evidence": evidence,
        "context": context,
        "evidence_findings": {
            "evidence_available": True,
            "total_documents": len(evidence)
        }
    }


def calculate_estimate(state: AssessmentState) -> AssessmentState:
    claim = state.get("claim")

    if not claim:
        return {"errors": ["CLAIM_DETAILS_MISSING"]}

    required_fields = [
        "damage_type",
        "vehicle_type",
        "severity"
    ]

    missing_fields = [
        field for field in required_fields
        if not claim.get(field)
    ]

    if missing_fields:
        return {
            "missing_information": missing_fields,
            "errors": [
                f"MISSING_FIELD: {field}"
                for field in missing_fields
            ]
        }

    estimate = calculate_repair_estimate.invoke({
        "damage_type": claim["damage_type"],
        "vehicle_type": claim["vehicle_type"],
        "severity": claim["severity"]
    })

    if not estimate.get("ok"):
        return {
            "errors": [estimate.get("error_code")]
        }

    estimate.pop("ok", None)

    return {
        "estimate": estimate,
        "errors": []
    }


# def prepare_preliminary_report(
#     state: AssessmentState
# ) -> AssessmentState:

#     claim = state.get("claim", {})
#     policy_result = state.get("policy_result", {})
#     estimate = state.get("estimate", {})
#     evidence = state.get("retrieved_evidence", [])
#     errors = state.get("errors", [])

#     missing_information = list(
#         state.get("missing_information", [])
#     )

#     required_fields = [
#         "policy_number",
#         "incident_date",
#         "damage_type",
#         "vehicle_type",
#         "severity"
#     ]

#     for field in required_fields:
#         if not claim.get(field):
#             missing_information.append(field)

#     if not evidence:
#         missing_information.append("supporting_evidence")

#     missing_information = list(
#         dict.fromkeys(missing_information)
#     )

#     coverage_result = policy_result.get(
#         "coverage_result", "unknown"
#     )

#     if coverage_result == "not_covered":
#         recommendation = "recommend_rejection"

#         reason = policy_result.get(
#             "explanation",
#             "Damage is not covered under the policy."
#         )

#     elif missing_information or errors:
#         recommendation = "request_more_information"

#         reason = (
#             "Additional information or evidence is "
#             "required before progressing the assessment."
#         )

#     elif coverage_result == "needs_review":
#         recommendation = "manual_review"

#         reason = policy_result.get(
#             "explanation",
#             "Policy coverage requires manual review."
#         )

#     elif coverage_result == "covered" and estimate:
#         recommendation = "recommend_progression"

#         reason = (
#             "The deterministic policy check indicates "
#             "coverage and a repair estimate is available. "
#             "Human verification is required."
#         )

#     else:
#         recommendation = "manual_review"

#         reason = "Unable to establish a clear recommendation."

#     report = {
#         "assessment_id": state["assessment_id"],
#         "claim_id": state.get("claim_id"),

#         "claim_summary": {
#             "policy_number": claim.get("policy_number"),
#             "incident_date": claim.get("incident_date"),
#             "vehicle_type": claim.get("vehicle_type"),
#             "damage_type": claim.get("damage_type"),
#             "severity": claim.get("severity"),
#             "description": claim.get(
#                 "reported_description"
#             )
#         },

#         "policy_assessment": policy_result,

#         "repair_estimate": {
#             "total": estimate.get("total"),
#             "currency": estimate.get("currency"),
#             "line_items": estimate.get("line_items", []),
#             "assumptions": estimate.get("assumptions", [])
#         },

#         "supporting_evidence": evidence,

#         "recommendation": recommendation,
#         "reason": reason,

#         "missing_information": missing_information,
#         "errors": errors,

#         "requires_human_review": True,
#         "is_final_assessment": False,

#         "created_at": datetime.now(
#             timezone.utc
#         ).isoformat()
#     }

#     return {
#         "preliminary_report": report,
#         "missing_information": missing_information,
#         "policy_findings": policy_result,
#         "status": "preliminary_assessment_completed"
#     }

def prepare_preliminary_report(
    state: AssessmentState
) -> AssessmentState:

    claim = state.get("claim", {})
    policy_result = state.get("policy_result", {})
    estimate = state.get("estimate", {})
    evidence = state.get("retrieved_evidence", [])
    errors = state.get("errors", [])

    workflow_type = state.get("workflow_type", "claim")

    # Specialist results
    evidence_analysis = state.get("evidence_analysis") or {}
    dispute_analysis = state.get("dispute_analysis") or {}

    missing_information = list(
        state.get("missing_information", [])
    )
    missing_information.extend(claim.get("evidence_missing", []))
    missing_information.extend(evidence_analysis.get("missing_information", []))
    missing_information.extend(dispute_analysis.get("missing_information", []))

    required_fields = [
        "policy_number",
        "incident_date",
        "damage_type",
        "vehicle_type",
        "severity"
    ]

    for field in required_fields:
        if not claim.get(field):
            missing_information.append(field)

    if not evidence:
        missing_information.append("supporting_evidence")

    missing_information = list(
        dict.fromkeys(missing_information)
    )

    coverage_result = policy_result.get(
        "coverage_result", "unknown"
    )

    if coverage_result == "not_covered":
        recommendation = "recommend_rejection"

        reason = policy_result.get(
            "explanation",
            "Damage is not covered under the policy."
        )

    elif missing_information or errors:
        recommendation = "request_more_information"

        reason = (
            "Additional information or evidence is "
            "required before progressing the assessment."
        )

    elif coverage_result == "needs_review":
        recommendation = "manual_review"

        reason = policy_result.get(
            "explanation",
            "Policy coverage requires manual review."
        )

    elif coverage_result == "covered" and estimate:
        recommendation = "recommend_progression"

        reason = (
            "The deterministic policy check indicates "
            "coverage and a repair estimate is available. "
            "Human verification is required."
        )

    else:
        recommendation = "manual_review"

        reason = "Unable to establish a clear recommendation."

    # Prepare preliminary report
    report = {
        "assessment_id": state["assessment_id"],
        "claim_id": state.get("claim_id"),
        "workflow_type": workflow_type,

        "claim_summary": {
            "policy_number": claim.get("policy_number"),
            "incident_date": claim.get("incident_date"),
            "vehicle_type": claim.get("vehicle_type"),
            "damage_type": claim.get("damage_type"),
            "severity": claim.get("severity"),
            "description": claim.get(
                "reported_description"
            )
        },

        "policy_assessment": policy_result,

        "repair_estimate": {
            "total": estimate.get("total"),
            "currency": estimate.get("currency"),
            "line_items": estimate.get("line_items", []),
            "assumptions": estimate.get("assumptions", [])
        },

        "supporting_evidence": evidence,

        # Evidence specialist analysis
        "evidence_specialist_analysis": evidence_analysis,

        "recommendation": recommendation,
        "reason": reason,

        "missing_information": missing_information,
        "errors": errors,

        "requires_human_review": True,
        "is_final_assessment": False,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    # Include dispute analysis only for dispute workflow
    if workflow_type == "dispute":

        report["dispute_analysis"] = state.get(
            "dispute_analysis", {}
        )

    return {
        "preliminary_report": report,
        "missing_information": missing_information,
        "policy_findings": policy_result,
        "status": "preliminary_assessment_completed"
    }

def create_review_request(
    state: AssessmentState
) -> AssessmentState:

    assessment_id = state["assessment_id"]

    review_id = str(
        uuid5(
            NAMESPACE_URL,
            f"knowledgehub:review:{assessment_id}"
        )
    )

    report = state.get("preliminary_report", {})

    review_request = {
        "review_id": review_id,
        "assessment_id": assessment_id,
        "claim_id": state.get("claim_id"),

        "original_recommendation": report.get(
            "recommendation"
        ),

        "reason": report.get("reason"),

        "missing_information": state.get(
            "missing_information", []
        ),

        "status": "pending",

        "idempotency_key": review_id,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return {
        "review_id": review_id,
        "review_request": review_request,
        "status": "pending_human_review"
    }

def create_review_request(
    state: AssessmentState
) -> AssessmentState:

    assessment_id = state["assessment_id"]

    review_id = str(
        uuid5(
            NAMESPACE_URL,
            f"knowledgehub:review:{assessment_id}"
        )
    )

    report = state.get("preliminary_report", {})

    review_request = {
        "review_id": review_id,
        "assessment_id": assessment_id,
        "claim_id": state.get("claim_id"),

        "original_recommendation": report.get(
            "recommendation"
        ),

        "reason": report.get("reason"),

        "missing_information": state.get(
            "missing_information", []
        ),

        "status": "pending",

        "idempotency_key": review_id,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return {
        "review_id": review_id,
        "review_request": review_request,
        "status": "pending_human_review"
    }

def human_review(
    state: AssessmentState
) -> AssessmentState:

    review_request = state["review_request"]
    report = state["preliminary_report"]

    payload = {
        "review_id": state["review_id"],
        "assessment_id": state["assessment_id"],
        "claim_id": state["claim_id"],

        "preliminary_report": report,

        "allowed_decisions": [
            "approve",
            "reject",
            "amend",
            "request_more_information"
        ]
    }

    # Pause execution until a valid reviewer response

    while True:

        response = interrupt(payload)

        try:
            decision = ReviewDecision.model_validate(
                response
            )

        except ValidationError as exc:

            payload = {
                **payload,
                "validation_error": str(exc)
            }

            continue

        # Validate review ID

        if decision.review_id != state["review_id"]:

            payload = {
                **payload,
                "validation_error": "Invalid review ID"
            }

            continue

        # Validate revised recommendation for amend and override

        if (
            decision.decision in ["amend", "override"]
            and not decision.revised_recommendation
        ):

            payload = {
                **payload,
                "validation_error": (
                    "Revised recommendation is "
                    "required for amend or override"
                )
            }

            continue

        # Validate missing information

        if (
            decision.decision == "request_more_information"
            and not decision.missing_information
        ):

            payload = {
                **payload,
                "validation_error": (
                    "Specify the required information"
                )
            }

            continue

        break

    previous_status = state["status"]

    original_recommendation = report.get(
        "recommendation"
    )

    missing_information = state.get(
        "missing_information", []
    )

    # Process human review decision

    if decision.decision == "approve":

        new_status = "review_approved"

        final_recommendation = original_recommendation

    elif decision.decision == "reject":

        new_status = "review_rejected"

        final_recommendation = "recommend_rejection"

    elif decision.decision in ["amend", "override"]:

        new_status = "review_amended"

        final_recommendation = (
            decision.revised_recommendation
        )

    elif decision.decision == "request_more_information":

        new_status = "awaiting_information"

        final_recommendation = (
            "request_more_information"
        )

        missing_information = list(dict.fromkeys(
            missing_information
            + decision.missing_information
        ))

    # Create decision record for audit history

    decision_record = {
        "review_id": decision.review_id,
        "decision": decision.decision,
        "reviewer_id": decision.reviewer_id,
        "reason": decision.reason,

        "original_recommendation": original_recommendation,

        "revised_recommendation": (
            decision.revised_recommendation
        ),

        "final_recommendation": final_recommendation,

        "previous_status": previous_status,
        "new_status": new_status,

        "missing_information": missing_information,

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat()
    }

    # Update assessment state

    return {
        "human_decision": decision_record,

        "review_history": [decision_record],

        "review_request": {
            **review_request,
            "status": new_status
        },

        "missing_information": missing_information,

        "status": new_status
    }


def policy_specialist(
    state: AssessmentState
) -> AssessmentState:

    result = check_policy(state)

    return {
        **result,
        "completed_workers": ["policy"],
        "audit_log": [
            audit_event("policy_specialist_completed")
        ]
    }

def repair_specialist(
    state: AssessmentState
) -> AssessmentState:

    if state.get("claim", {}).get("damage_type") == "theft":
        result = {
            "estimate": {
                "applicable": False,
                "reason": "Repair estimate is not applicable to theft."
            }
        }

    else:
        result = calculate_estimate(state)

    return {
        **result,
        "completed_workers": ["repair"],
        "audit_log": [
            audit_event("repair_specialist_completed")
        ]
    }


def approve_assessment(
    state: AssessmentState
) -> AssessmentState:

    decision = state["human_decision"]

    return {
        "status": "review_approved",
        "final_recommendation": decision["final_recommendation"],
        "audit_log": [
            audit_event("assessment_approved")
        ]
    }

def reject_assessment(
    state: AssessmentState
) -> AssessmentState:

    return {
        "status": "review_rejected",
        "final_recommendation": "recommend_rejection",
        "audit_log": [
            audit_event("assessment_rejected")
        ]
    }

def amend_assessment(
    state: AssessmentState
) -> AssessmentState:

    decision = state["human_decision"]

    return {
        "status": "review_amended",
        "final_recommendation": decision["final_recommendation"],
        "audit_log": [
            audit_event("assessment_amended")
        ]
    }

def request_information(
    state: AssessmentState
) -> AssessmentState:

    return {
        "status": "awaiting_information",
        "final_recommendation": "request_more_information",
        "audit_log": [
            audit_event("additional_information_requested")
        ]
    }

def finalize_assessment(
    state: AssessmentState
) -> AssessmentState:

    final_report = {
        "assessment_id": state["assessment_id"],
        "claim_id": state["claim_id"],
        "preliminary_report": state["preliminary_report"],
        "human_decision": state["human_decision"],
        "final_recommendation": state["final_recommendation"],
        "status": state["status"],
        "review_history": state.get("review_history", []),
        "missing_information": state.get("missing_information", []),
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    return {
        "final_report": final_report,
        "audit_log": [
            audit_event("assessment_report_generated")
        ]
    }

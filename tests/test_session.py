from uuid import uuid4
from langgraph.types import Command

from src.workflow.graph import assessment_graph


def start_assessment(claim_id):

    assessment_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": assessment_id
        }
    }

    initial_state = {
        "claim_id": claim_id,
        "assessment_id": assessment_id,
        "workflow_type": "claim",
        "status": "processing",
        "errors": [],
        "missing_information": [],
        "completed_workers": [],
        "review_history": [],
        "audit_log": []
    }

    assessment_graph.invoke(initial_state, config=config)

    return config


def resume_assessment(config, decision, reason):

    snapshot = assessment_graph.get_state(config)

    return assessment_graph.invoke(
        Command(
            resume={
                "review_id": snapshot.values["review_id"],
                "reviewer_id": "REVIEWER-001",
                "decision": decision,
                "reason": reason
            }
        ),
        config=config
    )


# Start two independent sessions

session_a = start_assessment("CLM-1004")
session_b = start_assessment("CLM-1002")

state_a = assessment_graph.get_state(session_a)
state_b = assessment_graph.get_state(session_b)

assert state_a.values["claim_id"] == "CLM-1004"
assert state_b.values["claim_id"] == "CLM-1002"

assert state_a.values["status"] == "pending_human_review"
assert state_b.values["status"] == "pending_human_review"


# Resume only session A

result_a = resume_assessment(
    session_a,
    "approve",
    "The preliminary recommendation has been reviewed."
)

# Session B must still be paused

state_b = assessment_graph.get_state(session_b)

assert state_b.values["status"] == "pending_human_review"


# Resume session B independently

result_b = resume_assessment(
    session_b,
    "reject",
    "Third-party policy excludes own vehicle damage."
)


assert result_a["status"] == "review_approved"
assert result_b["status"] == "review_rejected"

assert result_a["review_id"] != result_b["review_id"]

print("Session A:", result_a["status"])
print("Session B:", result_b["status"])

print("Session isolation test passed.")
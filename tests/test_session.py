from uuid import uuid4
from pprint import pprint

from langgraph.types import Command

from src.workflow.graph import assessment_graph


def start_assessment(claim_id):

    assessment_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": assessment_id
        }
    }

    print("\n" + "=" * 60)
    print("STARTING ASSESSMENT")
    print("=" * 60)

    print("Claim ID:", claim_id)
    print("Assessment ID:", assessment_id)
    print("Thread ID:", config["configurable"]["thread_id"])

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

    print("\nInitial state:")
    pprint(initial_state)

    print("\nInvoking assessment graph...")

    assessment_graph.invoke(initial_state, config=config)

    snapshot = assessment_graph.get_state(config)

    print("\nGraph execution paused.")
    print("Claim ID:", snapshot.values["claim_id"])
    print("Assessment ID:", snapshot.values["assessment_id"])
    print("Current status:", snapshot.values["status"])
    print("Review ID:", snapshot.values.get("review_id"))
    print("Next nodes:", snapshot.next)
    print("Completed workers:", snapshot.values.get("completed_workers"))

    return config


def resume_assessment(config, decision, reason):

    snapshot = assessment_graph.get_state(config)

    print("\n" + "=" * 60)
    print("RESUMING ASSESSMENT")
    print("=" * 60)

    print("Thread ID:", config["configurable"]["thread_id"])
    print("Assessment ID:", snapshot.values["assessment_id"])
    print("Claim ID:", snapshot.values["claim_id"])
    print("Previous status:", snapshot.values["status"])
    print("Review ID:", snapshot.values["review_id"])

    review_data = {
        "review_id": snapshot.values["review_id"],
        "reviewer_id": "REVIEWER-001",
        "decision": decision,
        "reason": reason
    }

    print("\nHuman review input:")
    pprint(review_data)

    print("\nResuming graph from saved checkpoint...")

    result = assessment_graph.invoke(
        Command(resume=review_data),
        config=config
    )

    print("\nGraph execution finished.")
    print("Claim ID:", result["claim_id"])
    print("Assessment ID:", result["assessment_id"])
    print("Review ID:", result["review_id"])
    print("Final status:", result["status"])

    print("\nReview history:")
    pprint(result.get("review_history"))

    return result


# Start two independent sessions

print("\nCreating Session A")
session_a = start_assessment("CLM-1004")

print("\nCreating Session B")
session_b = start_assessment("CLM-1002")


# Retrieve saved checkpoints

print("\n" + "=" * 60)
print("CHECKING INDEPENDENT SESSION STATES")
print("=" * 60)

state_a = assessment_graph.get_state(session_a)
state_b = assessment_graph.get_state(session_b)

print("\nSession A:")
print("Thread ID:", session_a["configurable"]["thread_id"])
print("Assessment ID:", state_a.values["assessment_id"])
print("Claim ID:", state_a.values["claim_id"])
print("Status:", state_a.values["status"])
print("Review ID:", state_a.values.get("review_id"))

print("\nSession B:")
print("Thread ID:", session_b["configurable"]["thread_id"])
print("Assessment ID:", state_b.values["assessment_id"])
print("Claim ID:", state_b.values["claim_id"])
print("Status:", state_b.values["status"])
print("Review ID:", state_b.values.get("review_id"))

assert state_a.values["claim_id"] == "CLM-1004"
assert state_b.values["claim_id"] == "CLM-1002"

assert state_a.values["status"] == "pending_human_review"
assert state_b.values["status"] == "pending_human_review"

assert state_a.values["assessment_id"] != state_b.values["assessment_id"]

print("\nBoth sessions are independently paused.")


# Resume only session A

print("\nApproving Session A...")

result_a = resume_assessment(
    session_a,
    "approve",
    "The preliminary recommendation has been reviewed."
)


# Session B must still be paused

print("\n" + "=" * 60)
print("VERIFYING SESSION ISOLATION")
print("=" * 60)

state_b = assessment_graph.get_state(session_b)

print("\nSession A:")
print("Assessment ID:", result_a["assessment_id"])
print("Status:", result_a["status"])

print("\nSession B:")
print("Assessment ID:", state_b.values["assessment_id"])
print("Status:", state_b.values["status"])

assert state_b.values["status"] == "pending_human_review"

print("\nSession B remains unaffected by Session A.")


# Resume session B independently

print("\nRejecting Session B...")

result_b = resume_assessment(
    session_b,
    "reject",
    "Third-party policy excludes own vehicle damage."
)


# Final verification

print("\n" + "=" * 60)
print("FINAL TEST RESULTS")
print("=" * 60)

assert result_a["status"] == "review_approved"
assert result_b["status"] == "review_rejected"

assert result_a["review_id"] != result_b["review_id"]
assert result_a["assessment_id"] != result_b["assessment_id"]

print("\nSession A:")
print("Claim ID:", result_a["claim_id"])
print("Assessment ID:", result_a["assessment_id"])
print("Thread ID:", session_a["configurable"]["thread_id"])
print("Review ID:", result_a["review_id"])
print("Status:", result_a["status"])

print("\nSession B:")
print("Claim ID:", result_b["claim_id"])
print("Assessment ID:", result_b["assessment_id"])
print("Thread ID:", session_b["configurable"]["thread_id"])
print("Review ID:", result_b["review_id"])
print("Status:", result_b["status"])

print("\n" + "=" * 60)
print("All assertions passed.")
print("Session isolation test passed.")
print("=" * 60)


#uv run python -m tests.test_session
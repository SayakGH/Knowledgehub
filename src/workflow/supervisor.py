from src.workflow.state import AssessmentState


def supervisor(state: AssessmentState) -> AssessmentState:

    completed = state.get("completed_workers", [])

    if "policy" not in completed:
        next_node = "policy_specialist"

    elif "evidence" not in completed:
        next_node = "evidence_specialist"

    elif "repair" not in completed:
        next_node = "repair_specialist"

    elif (
        state.get("workflow_type") == "dispute"
        and "dispute" not in completed
    ):
        next_node = "dispute_specialist"

    else:
        next_node = "prepare_preliminary_report"

    return {"next_node": next_node}


def supervisor_router(state: AssessmentState) -> str:
    return state["next_node"]
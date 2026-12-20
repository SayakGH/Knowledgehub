from langgraph.graph import StateGraph, START, END

from src.workflow.state import AssessmentState
from src.infra.database import checkpointer

from src.workflow.supervisor import (
    supervisor,
    supervisor_router
)

from src.workflow.nodes import (
    load_claim,
    policy_specialist,
    # evidence_specialist,
    repair_specialist,
    # dispute_specialist,
    prepare_preliminary_report,
    create_review_request,
    human_review,
    approve_assessment,
    reject_assessment,
    amend_assessment,
    request_information,
    collect_information,
    finalize_assessment
)

from src.workflow.specialist import (
    evidence_specialist,
    dispute_specialist
)


def load_claim_router(state: AssessmentState) -> str:

    if state.get("claim") and not state.get("errors"):
        return "supervisor"

    return "failed"


def mark_failed(state: AssessmentState) -> AssessmentState:
    return {"status": "failed"}


def review_router(state: AssessmentState) -> str:

    decision = state["human_decision"]["decision"]

    routes = {
        "approve": "approve_assessment",
        "reject": "reject_assessment",
        "amend": "amend_assessment",
        "request_more_information": "request_information"
    }

    return routes[decision]


def create_graph():

    graph = StateGraph(AssessmentState)

    # Register nodes

    graph.add_node("load_claim", load_claim)
    graph.add_node("supervisor", supervisor)
    graph.add_node("failed", mark_failed)

    graph.add_node("policy_specialist", policy_specialist)
    graph.add_node("evidence_specialist", evidence_specialist)
    graph.add_node("repair_specialist", repair_specialist)
    graph.add_node("dispute_specialist", dispute_specialist)

    graph.add_node(
        "prepare_preliminary_report",
        prepare_preliminary_report
    )

    graph.add_node(
        "create_review_request",
        create_review_request
    )

    graph.add_node("human_review", human_review)

    graph.add_node("approve_assessment", approve_assessment)
    graph.add_node("reject_assessment", reject_assessment)
    graph.add_node("amend_assessment", amend_assessment)
    graph.add_node("request_information", request_information)
    graph.add_node("collect_information", collect_information)
    graph.add_node("finalize_assessment", finalize_assessment)

    # Initial claim loading

    graph.add_edge(START, "load_claim")

    graph.add_conditional_edges(
        "load_claim",
        load_claim_router,
        {
            "supervisor": "supervisor",
            "failed": "failed"
        }
    )

    graph.add_edge("failed", END)

    # Supervisor routing

    graph.add_conditional_edges(
        "supervisor",
        supervisor_router,
        {
            "policy_specialist": "policy_specialist",
            "evidence_specialist": "evidence_specialist",
            "repair_specialist": "repair_specialist",
            "dispute_specialist": "dispute_specialist",
            "prepare_preliminary_report":
                "prepare_preliminary_report"
        }
    )

    # Specialists return control to supervisor

    for worker in [
        "policy_specialist",
        "evidence_specialist",
        "repair_specialist",
        "dispute_specialist"
    ]:
        graph.add_edge(worker, "supervisor")

    # Preliminary assessment and human review

    graph.add_edge(
        "prepare_preliminary_report",
        "create_review_request"
    )

    graph.add_edge(
        "create_review_request",
        "human_review"
    )

    # Route based on human decision

    graph.add_conditional_edges(
        "human_review",
        review_router,
        {
            "approve_assessment": "approve_assessment",
            "reject_assessment": "reject_assessment",
            "amend_assessment": "amend_assessment",
            "request_information": "request_information"
        }
    )

    # Finalize after human review

    for node in [
        "approve_assessment",
        "reject_assessment",
        "amend_assessment"
    ]:
        graph.add_edge(node, "finalize_assessment")

    graph.add_edge("request_information", "collect_information")
    graph.add_edge("collect_information", "create_review_request")

    graph.add_edge("finalize_assessment", END)

    return graph.compile(checkpointer=checkpointer)


assessment_graph = create_graph()

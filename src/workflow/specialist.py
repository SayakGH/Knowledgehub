from langchain_core.messages import SystemMessage, HumanMessage

from src.infra.llm import get_llm
from src.schemas.specialist import DisputeSpecialistOutput, EvidenceSpecialistOutput
from src.workflow.nodes import audit_event, retrieve_evidence
from src.workflow.state import AssessmentState



def evidence_specialist(
    state: AssessmentState
) -> AssessmentState:

    result = retrieve_evidence(state)

    claim = state.get("claim", {})
    policy = state.get("policy_result", {})
    context = result.get("context", "")

    if not context:
        return {
            **result,
            "evidence_analysis": None,
            "completed_workers": ["evidence"],
            "audit_log": [
                audit_event("evidence_specialist_completed")
            ]
        }

    messages = [
        SystemMessage(
            content="""
You are an Evidence Specialist for an insurance
claim assessment system.

Your responsibility is to analyze retrieved
insurance policy documents, claim evidence,
coverage conditions, exclusions, and SOPs.

Instructions:

1. Summarize the retrieved evidence.

2. Identify important findings relevant to
   the insurance claim.

3. Identify missing information or documents
   required for assessment.

4. Cite supporting evidence using evidence IDs
   such as EVIDENCE-1, EVIDENCE-2.

5. Determine whether manual review is required.

6. Base your analysis strictly on the retrieved
   evidence.

7. Do not invent facts, policy conditions,
   exclusions, or citations.

8. If evidence is insufficient or contradictory,
   recommend manual review.

9. Do not make a final claim approval or
   rejection decision.
"""
        ),

        HumanMessage(
            content=f"""
CLAIM DETAILS:
{claim}

POLICY DETAILS:
{policy}

RETRIEVED EVIDENCE:
{context}

Analyze the retrieved evidence and return
the structured assessment.
"""
        )
    ]

    try:
        llm = get_llm()
        structured_llm = llm.with_structured_output(
            EvidenceSpecialistOutput
        )
        analysis = structured_llm.invoke(messages)
        evidence_analysis = analysis.model_dump()

        event = "evidence_specialist_completed"

    except Exception as e:
        evidence_analysis = {
            "summary": "Automated evidence analysis failed.",
            "findings": [],
            "missing_information": [],
            "citations": [],
            "requires_manual_review": True
        }

        event = "evidence_specialist_fallback"
        print(f"Evidence specialist failed: {e}")

    return {
        **result,
        "evidence_analysis": evidence_analysis,
        "completed_workers": ["evidence"],
        "audit_log": [
            audit_event(event)
        ]
    }


def dispute_specialist(
    state: AssessmentState
) -> AssessmentState:

    # Step 1: Extract dispute information
    reason = state.get("dispute_reason")

    findings = {
        "dispute_reason": reason,
        "policy_findings": state.get("policy_result", {}),
        "repair_estimate": state.get("estimate", {}),
        "supporting_evidence": state.get("retrieved_evidence", []),
        "requires_manual_review": True
    }

    messages = [
        SystemMessage(
            content="""
You are a Dispute Specialist in an insurance
claim assessment system.

Your responsibility is to analyze disputes
raised during insurance claim processing.

Instructions:

1. Understand the dispute reason.

2. Analyze the policy findings to determine
   whether the dispute is supported by
   policy conditions.

3. Examine the repair estimate and identify
   any inconsistencies or concerns.

4. Review the supporting evidence.

5. Determine whether the dispute is:
   - Supported
   - Unsupported
   - Inconclusive

6. Identify missing information required
   to resolve the dispute.

7. Recommend appropriate next steps.

8. Determine whether manual review is required.

9. Base your conclusions strictly on the
   information provided.

10. Do not invent policy conditions,
    evidence, or claim details.

11. Do not make a final claim approval
    or rejection decision.
"""
        ),

        HumanMessage(
            content=f"""
DISPUTE DETAILS:

{findings}

Analyze the dispute and return
the structured assessment.
"""
        )
    ]

    try:
        llm = get_llm()

        structured_llm = llm.with_structured_output(
            DisputeSpecialistOutput
        )

        analysis = structured_llm.invoke(messages)

        dispute_analysis = analysis.model_dump()

        event = "dispute_specialist_completed"

    except Exception as e:

        print(f"Dispute specialist failed: {e}")

        dispute_analysis = {
            "summary": "Automated dispute analysis unavailable.",
            "dispute_status": "inconclusive",
            "policy_findings": [],
            "estimate_findings": [],
            "evidence_findings": [],
            "missing_information": [],
            "recommended_next_steps": [
                "Manually review the dispute reason.",
                "Verify applicable policy conditions.",
                "Review the repair estimate.",
                "Examine supporting evidence."
            ],
            "requires_manual_review": True
        }

        event = "dispute_specialist_fallback"

    return {
        "dispute_findings": findings,
        "dispute_analysis": dispute_analysis,
        "completed_workers": ["dispute"],
        "audit_log": [
            audit_event(event)
        ]
    }
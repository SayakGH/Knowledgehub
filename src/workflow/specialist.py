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

    existing_missing = (
        claim.get("evidence_missing", [])
        + state.get("missing_information", [])
    )

    existing_available = claim.get(
        "evidence_present", []
    )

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

Your responsibility is to analyze insurance policy
documents, claim evidence, coverage conditions,
exclusions and standard operating procedures.

INSTRUCTIONS:

1. Provide a concise summary of the retrieved evidence.

2. Identify important findings relevant to the
   current insurance claim.

3. Identify only additional information or documents
   required to assess the claim.

MISSING INFORMATION RULES:

4. Before identifying missing information, examine:

   - EXISTING MISSING INFORMATION
   - EXISTING AVAILABLE INFORMATION
   - CLAIM DETAILS

5. Never repeat information that is already listed
   in EXISTING MISSING INFORMATION. Those requirements
   will automatically be included in the assessment report.

6. Never request information that is already available
   in the claim.

7. Compare information semantically, not just through
   exact text matching. Different descriptions referring
   to the same document are considered duplicates.

8. Return every missing information item as a short,
   meaningful snake_case identifier.

9. Use generic document or field names instead of
   descriptions specific to the vehicle, incident,
   damage type or claim.

10. Prefer identifiers containing two to four words.
    Do not include explanations, sentences, punctuation,
    repetition or unnecessary qualifiers.

OUTPUT EXAMPLES:

- Police report as indicated in the claim details
  -> police_report

- Surveyor or physical inspection report for front
  bumper damage
  -> inspection_report

- Photographs showing damage to the front bumper
  -> damage_photos

- Detailed repair cost estimate from the workshop
  -> repair_estimate

- Valid driving licence of the vehicle driver
  -> driving_license

- Registration certificate of the insured vehicle
  -> vehicle_registration

- Confirmation of the exact date of the accident
  -> incident_date

- Written description of the accident
  -> incident_description

DUPLICATION EXAMPLE:

Existing missing information:
["police_report"]

Existing available information:
["vehicle_registration"]

Identified requirements:
- Police report describing the incident
- Surveyor inspection report
- Vehicle registration certificate

Correct missing_information output:
["inspection_report"]

Incorrect missing_information output:
["police_report", "police_report_describing_incident",
 "surveyor_inspection_report", "vehicle_registration"]

11. The examples illustrate formatting only.
    Do not automatically request these documents unless
    they are relevant and supported by the supplied evidence.

12. If no additional information is required, return
    an empty missing_information list.

EVIDENCE AND SAFETY RULES:

13. Cite supporting evidence using only evidence IDs
    present in the retrieved context.

14. Base your analysis strictly on the supplied claim,
    policy details and retrieved evidence.

15. Do not invent facts, policy conditions, exclusions,
    document requirements or citations.

16. If evidence is insufficient or contradictory,
    recommend manual review.

17. Do not make a final claim approval or
    rejection decision.

18. Before returning the structured response, ensure
    all missing information identifiers are concise,
    unique and not already present in the existing
    information lists.
"""
        ),

        HumanMessage(
            content=f"""
CLAIM DETAILS:
{claim}

POLICY DETAILS:
{policy}

EXISTING MISSING INFORMATION:
{existing_missing}

EXISTING AVAILABLE INFORMATION:
{existing_available}

RETRIEVED EVIDENCE:
{context}

Analyze the retrieved evidence and return the
structured assessment.

Return only newly identified missing information
using concise snake_case identifiers.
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
"""KnowledgeHub Streamlit frontend. Run: uv run streamlit run frontend/app.py"""
import json
from html import escape
import os
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4

import streamlit as st

st.set_page_config(page_title="KnowledgeHub | Claims", page_icon="📘", layout="wide", initial_sidebar_state="expanded")

st.markdown("""<style>
.block-container {max-width: 1320px; padding-top: 1.5rem;}
[data-testid="stMetric"] {background:rgba(128,128,128,.06);border:1px solid rgba(128,128,128,.18);border-radius:12px;padding:14px;}
[data-testid="stMetricValue"] {font-size:clamp(1.1rem,2vw,1.65rem);overflow-wrap:anywhere;white-space:normal;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:12px;}
.kh-grid {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:16px 0 22px;}
.kh-card {min-width:0;background:rgba(128,128,128,.065);border:1px solid rgba(128,128,128,.19);border-radius:14px;padding:18px 16px;}
.kh-label {font-size:.86rem;opacity:.8;margin-bottom:12px;}
.kh-value {font-size:clamp(1.12rem,1.8vw,1.65rem);font-weight:650;line-height:1.25;overflow-wrap:anywhere;word-break:normal;}
.kh-audit-event {border:1px solid rgba(128,128,128,.2);border-left:4px solid #5b8def;border-radius:12px;padding:14px 18px;margin:0 0 12px;background:rgba(128,128,128,.045);}
.kh-audit-event.decision {border-left-color:#26a269;}
.kh-audit-event.attention {border-left-color:#e5a50a;}
.kh-audit-meta {font-size:.82rem;opacity:.7;margin-bottom:5px;}
.kh-audit-title {font-size:1.05rem;font-weight:650;margin-bottom:5px;}
.kh-audit-description {font-size:.92rem;line-height:1.45;}
.kh-review-card {border:1px solid rgba(128,128,128,.2);border-left:4px solid #5b8def;border-radius:12px;padding:16px 18px;margin:0 0 12px;background:rgba(128,128,128,.045);}
.kh-review-card.approve {border-left-color:#26a269;}
.kh-review-card.reject {border-left-color:#c01c28;}
.kh-review-card.request_more_information {border-left-color:#e5a50a;}
.kh-review-title {font-size:1.08rem;font-weight:650;margin:4px 0 8px;}
.kh-review-detail {font-size:.92rem;line-height:1.5;margin-top:5px;overflow-wrap:anywhere;}
.kh-review-reason {font-size:.95rem;line-height:1.5;margin-top:10px;white-space:pre-wrap;overflow-wrap:anywhere;}
@media(max-width:900px){.kh-grid{grid-template-columns:repeat(2,minmax(0,1fr));}}
@media(max-width:480px){.kh-grid{grid-template-columns:1fr;}}
</style>""", unsafe_allow_html=True)

DEFAULT_URL = os.getenv("KNOWLEDGEHUB_API_URL", "http://localhost:8000")
for key, value in {
    "api_url": DEFAULT_URL,
    "session_id": str(uuid4()),
    "messages": [],
    "assessment": None,
    "active_assessment_id": "",
    "claim_data": None,
    "audit_data": None,
    "page": "Dashboard",
}.items():
    if key not in st.session_state:
        st.session_state[key] = value


def request(method, path, payload=None):
    url = st.session_state.api_url.strip().rstrip("/") + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = Request(url, data=data, method=method, headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=120) as response:
            text = response.read().decode("utf-8")
            return json.loads(text) if text else {}
    except HTTPError as exc:
        try:
            error = json.loads(exc.read().decode("utf-8")).get("detail", exc.reason)
        except (ValueError, UnicodeDecodeError):
            error = exc.reason
        if isinstance(error, (dict, list)):
            error = json.dumps(error, indent=2)
        raise RuntimeError(f"HTTP {exc.code}: {error}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Cannot connect to {url}. Check that FastAPI is running. ({exc})") from exc


def path_id(value):
    return quote(value.strip(), safe="")


def money(value, currency="INR"):
    if not isinstance(value, (int, float)):
        return "Not available"
    return f"₹{value:,.0f}" if currency == "INR" else f"{value:,.2f} {currency}"


def readable(value):
    return str(value).replace("_", " ").title() if value is not None else "Not available"


AUDIT_EVENT_INFO = {
    "policy_specialist_completed": ("Policy checked", "Policy dates and coverage rules were evaluated.", "standard"),
    "evidence_specialist_completed": ("Evidence reviewed", "Available evidence was checked for the assessment.", "standard"),
    "evidence_specialist_fallback": ("Evidence needs review", "Automated evidence analysis could not finish; manual review is needed.", "attention"),
    "repair_specialist_completed": ("Repair estimate prepared", "An indicative repair estimate was calculated where applicable.", "standard"),
    "dispute_specialist_completed": ("Dispute reviewed", "The dispute reason and assessment findings were analyzed.", "standard"),
    "dispute_specialist_fallback": ("Dispute needs review", "Automated dispute analysis could not finish; manual review is needed.", "attention"),
    "assessment_approved": ("Assessment approved", "A reviewer approved the assessment recommendation.", "decision"),
    "assessment_rejected": ("Assessment rejected", "A reviewer rejected the assessment recommendation.", "decision"),
    "assessment_amended": ("Assessment amended", "A reviewer changed the assessment recommendation.", "decision"),
    "additional_information_requested": ("More information requested", "A reviewer requested information before proceeding.", "attention"),
    "assessment_report_generated": ("Final report generated", "The reviewed assessment report was recorded.", "decision"),
    "review_request_created": ("Review request created", "A new human review round is ready.", "standard"),
    "additional_information_received": ("Additional information received", "Submitted information is ready for human verification.", "attention"),
}


def audit_timestamp(value):
    if not value:
        return "Time not recorded"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%d %b %Y, %H:%M:%S UTC")
    except ValueError:
        return str(value)


def alert_error(exc):
    st.error(str(exc))


def set_assessment(data):
    st.session_state.assessment = data
    st.session_state.audit_data = None


def details(data):
    if not isinstance(data, dict):
        st.write(data)
        return
    for key, value in data.items():
        if isinstance(value, (dict, list)):
            with st.expander(readable(key), expanded=False):
                st.json(value)
        else:
            st.markdown(f"**{readable(key)}:** {value if value is not None else 'N/A'}")


def specialist_section(title, analysis, dispute=False):
    with st.container(border=True):
        st.subheader(title)
        if not isinstance(analysis, dict) or not analysis:
            st.info("Specialist analysis is not available in the assessment response.")
            return
        if dispute:
            st.write("**Dispute validity:**", readable(analysis.get("dispute_validity") or analysis.get("dispute_status")))
        review = analysis.get("requires_manual_review", analysis.get("manual_review_required"))
        if review is True:
            st.warning("Manual review required")
        elif review is False:
            st.success("No manual review flagged")
        st.markdown("**Summary**")
        st.write(analysis.get("summary") or "No summary provided.")
        for heading, key in [
            ("Findings", "findings"),
            ("Missing information", "missing_information"),
            ("Recommendations", "recommendations") if dispute else ("Citations", "citations"),
        ]:
            st.markdown(f"**{heading}**")
            values = analysis.get(key) or []
            if dispute and key == "findings" and not values:
                values = (analysis.get("policy_findings", [])
                          + analysis.get("estimate_findings", [])
                          + analysis.get("evidence_findings", []))
            if dispute and key == "recommendations" and not values:
                values = analysis.get("recommended_next_steps") or []
            if isinstance(values, str):
                values = [values]
            if values:
                for value in values:
                    st.markdown(f"- {value}")
            else:
                st.caption("None provided")


def render_specialists(data, report):
    workflow = str(data.get("workflow_type") or report.get("workflow_type") or "claim").strip().lower()
    evidence = (report.get("evidence_specialist_analysis") or
                report.get("evidence_analysis") or
                data.get("evidence_specialist_analysis") or
                data.get("evidence_analysis") or {})
    dispute = (report.get("dispute_specialist_analysis") or
               report.get("dispute_analysis") or
               data.get("dispute_specialist_analysis") or
               data.get("dispute_analysis") or {})
    st.divider()
    st.header("Specialist analysis")
    if workflow == "dispute":
        a, b = st.columns(2)
        with a:
            specialist_section("Evidence specialist", evidence)
        with b:
            specialist_section("Dispute specialist", dispute, dispute=True)
    else:
        specialist_section("Evidence specialist", evidence)



def render_final_report(final_report):
    decision = final_report.get("human_decision") or {}
    preliminary = final_report.get("preliminary_report") or {}
    reviews = final_report.get("review_history") or []
    submitted = preliminary.get("submitted_information") or []
    missing = final_report.get("missing_information") or []

    st.header("Final report")
    st.caption(
        f"Assessment {final_report.get('assessment_id') or 'N/A'} · "
        f"Claim {final_report.get('claim_id') or 'N/A'} · "
        f"Generated {audit_timestamp(final_report.get('created_at'))}"
    )
    cards = [
        ("Status", readable(final_report.get("status"))),
        ("Recommendation", readable(final_report.get("final_recommendation"))),
        ("Reviewer decision", readable(decision.get("decision"))),
        ("Review rounds", len(reviews) if reviews else "Not available"),
    ]
    markup = "".join(
        f'<div class="kh-card"><div class="kh-label">{escape(str(label))}</div>'
        f'<div class="kh-value">{escape(str(value))}</div></div>'
        for label, value in cards
    )
    st.markdown(f'<div class="kh-grid">{markup}</div>', unsafe_allow_html=True)

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("#### Review outcome")
            st.write("**Original recommendation:**", readable(preliminary.get("recommendation")))
            st.write("**Final recommendation:**", readable(final_report.get("final_recommendation")))
            st.write("**Reviewer:**", decision.get("reviewer_id") or "Not recorded")
            st.write("**Reason:**", decision.get("reason") or "Not recorded")
    with right:
        with st.container(border=True):
            st.markdown("#### Information status")
            st.write("**Submitted documents:**", ", ".join(map(readable, submitted)) if submitted else "None")
            st.write("**Still missing:**", ", ".join(map(readable, missing)) if missing else "None")
            if preliminary.get("information_verification_required"):
                st.warning("Submitted document names still require human verification.")
    st.caption("This report records an assessment recommendation, not a claim payment decision.")
    with st.expander("Original final report JSON", expanded=False):
        st.json(final_report)

def assessment_panel(data):
    if not data:
        st.info("No assessment selected. Start an assessment or load an existing ID.")
        return
    report = data.get("preliminary_report") or {}
    policy = report.get("policy_assessment") or {}
    estimate = report.get("repair_estimate") or {}
    summary = report.get("claim_summary") or {}
    review = data.get("review_request") or {}
    final_report = data.get("final_report") or {}

    st.subheader("Assessment overview")
    st.caption(f"Assessment ID: {data.get('assessment_id', 'N/A')}")
    # Responsive cards avoid Streamlit metric truncation of long statuses.
    cards = [
        ("Claim", data.get("claim_id") or "N/A"),
        ("Status", readable(data.get("status"))),
        ("Coverage", readable(policy.get("coverage_result"))),
        ("Repair estimate", money(estimate.get("total"), estimate.get("currency", "INR"))),
    ]
    markup = "".join(
        f'<div class="kh-card"><div class="kh-label">{escape(str(label))}</div>'
        f'<div class="kh-value">{escape(str(value))}</div></div>'
        for label, value in cards
    )
    st.markdown(f'<div class="kh-grid">{markup}</div>', unsafe_allow_html=True)

    if data.get("next_action") == "submit_review":
        st.warning("Human review is pending. Open the Human Review page to submit a decision.")
    elif data.get("next_action") == "submit_information":
        st.warning("Additional information is requested. Open Human Review to provide it.")
    if report.get("requires_human_review"):
        st.info("This is a preliminary assessment, not a final claim decision.")
    if data.get("evidence_retrieval") == "unavailable":
        st.caption("Evidence retrieval is currently unavailable in the backend.")

    if final_report:
        render_final_report(final_report)

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("#### Claim details")
            for label, key in [("Policy number", "policy_number"), ("Incident date", "incident_date"),
                               ("Vehicle", "vehicle_type"), ("Damage", "damage_type"), ("Severity", "severity")]:
                st.markdown(f"**{label}:** {readable(summary.get(key)) if key not in ('policy_number', 'incident_date') else summary.get(key, 'N/A')}")
            if summary.get("description"):
                st.write(summary["description"])
        with st.container(border=True):
            st.markdown("#### Policy assessment")
            st.write(f"**Type:** {readable(policy.get('policy_type'))}")
            st.write(f"**Coverage:** {readable(policy.get('coverage_result'))}")
            active = policy.get("policy_active_on_date")
            st.write(f"**Active on incident date:** {'Yes' if active is True else 'No' if active is False else 'Unknown'}")
            st.write(f"**Insured declared value:** {money(policy.get('insured_declared_value'))}")
            st.write(f"**Deductible:** {money(policy.get('deductible_inr'))}")
            if policy.get("explanation"):
                st.info(policy["explanation"])
    with right:
        with st.container(border=True):
            st.markdown("#### Repair estimate")
            items = estimate.get("line_items") or []
            if items:
                st.dataframe([{"Category": readable(i.get("category")), "Amount": money(i.get("amount"), estimate.get("currency", "INR"))} for i in items], width="stretch", hide_index=True)
            st.metric("Indicative total", money(estimate.get("total"), estimate.get("currency", "INR")))
            if estimate.get("assumptions"):
                with st.expander("Estimate assumptions"):
                    for item in estimate["assumptions"]:
                        st.write("•", item)
        with st.container(border=True):
            st.markdown("#### Recommendation")
            recommendation = final_report.get("final_recommendation") or report.get("recommendation")
            reason = (final_report.get("human_decision") or {}).get("reason") or report.get("reason")
            st.markdown(f"**{readable(recommendation)}**")
            st.write(reason or "No explanation provided.")
            missing = (final_report.get("missing_information", []) if final_report
                       else report.get("missing_information") or review.get("missing_information") or [])
            if missing:
                st.warning("Missing information: " + ", ".join(map(readable, missing)))
            st.caption(f"Review status: {readable(review.get('status'))}")

    with st.container(border=True):
        st.markdown("#### Additional Information")
        st.write("**Current status:**", readable(data.get("status")))
        st.write("**Review round:**", review.get("review_round") or "Not available")
        submitted = list(data.get("submitted_information") or [])
        st.markdown("**Previously submitted information**")
        if submitted:
            for item in submitted:
                st.write("•", readable(item))
        else:
            st.caption("No additional information submitted yet.")
        remaining = list(dict.fromkeys((report.get("missing_information") or []) + (data.get("requested_information") or [])))
        st.markdown("**Remaining missing information**")
        if remaining:
            for item in remaining:
                st.write("•", readable(item))
        else:
            st.caption("None recorded.")
        verification = report.get("information_verification_required") is True
        st.write("**Human verification required:**", "Yes" if verification else "No submitted information to verify")
        if submitted:
            st.caption("Submitted information has not been independently verified. Original specialist findings and repair estimates have not been recalculated.")

    render_specialists(data, report)

    if report.get("supporting_evidence"):
        st.subheader("Supporting evidence")
        for item in report["supporting_evidence"]:
            metadata = item.get("metadata", {})
            with st.expander(item["evidence_id"]):
                st.write("**Document:**", metadata.get("document_id", "Unknown"))
                st.write("**Source:**", metadata.get("source", "Unknown"))
                st.write("**Version:**", metadata.get("version", "Unknown"))
                page = metadata.get("page")
                page_label = metadata.get("page_label")
                if page_label is None:
                    page_label = page + 1 if isinstance(page, int) else "Unknown"
                st.write("**Page:**", page_label)
                st.text(item.get("content", ""))

    if review:
        with st.expander("Review request metadata"):
            details(review)
    if data.get("errors") or report.get("errors"):
        st.error("; ".join(map(str, (data.get("errors") or []) + (report.get("errors") or []))))
    with st.expander("Full assessment JSON"):
        st.json(data)


with st.sidebar:
    st.title("📘 KnowledgeHub")
    st.caption("Claims intelligence workspace")
    st.radio("Navigation", ["Dashboard", "AI Assistant", "Claims", "Human Review", "Audit Trail"], key="page")
    st.divider()
    if st.button("🧹 Reset UI data", width="stretch", help="Clear displayed data from this session without deleting backend records."):
        st.session_state.assessment = None
        st.session_state.active_assessment_id = ""
        st.session_state.claim_data = None
        st.session_state.audit_data = None
        st.session_state.messages = []
        st.rerun()
    st.caption("Reset only clears UI session data, not saved backend assessments or audit logs.")
    st.divider()
    st.text_input("FastAPI URL", key="api_url")
    if st.button("Check connection", width="stretch"):
        try:
            st.success(request("GET", "/").get("message", "Connected"))
        except RuntimeError as exc:
            alert_error(exc)
    st.caption("API :8000 · Streamlit :8501")

# Render diagnostics in the app rather than leaving a seemingly empty page.
# If the server shows a blank page, check the terminal for the original traceback.
page = st.session_state.page
st.title({"Dashboard": "Claims Dashboard", "AI Assistant": "AI Knowledge Assistant", "Claims": "Claims & Assessments", "Human Review": "Human Review", "Audit Trail": "Audit Trail"}[page])
st.caption("KnowledgeHub | Insurance claims assessment and human-in-the-loop review")

if page == "Dashboard":
    data = st.session_state.assessment
    if data:
        assessment_panel(data)
    else:
        st.info("Welcome. Open Claims to create an assessment, or Human Review to load one by ID.")
        c1, c2, c3 = st.columns(3)
        with c1:
            with st.container(border=True):
                st.markdown("#### 1. Find a claim")
                st.write("Look up a claim and begin a preliminary assessment.")
        with c2:
            with st.container(border=True):
                st.markdown("#### 2. Review")
                st.write("Inspect coverage, repair estimates and missing evidence.")
        with c3:
            with st.container(border=True):
                st.markdown("#### 3. Decide & audit")
                st.write("Submit a reviewer decision and inspect workflow events.")

elif page == "AI Assistant":
    mode = st.radio("Assistant mode", ["RAG", "General"], horizontal=True)
    st.text_input("Conversation session", key="session_id",
                  on_change=lambda: st.session_state.update(messages=[]))
    col1, col2 = st.columns(2)
    if col1.button("Load history", width="stretch"):
        try:
            history = request("GET", f"/api/v1/history/{path_id(st.session_state.session_id)}")
            st.session_state.messages = [{"role": "assistant" if m.get("role") in ("ai", "assistant") else "user", "content": m.get("content", "")} for m in history.get("messages", [])]
        except RuntimeError as exc:
            alert_error(exc)
    if col2.button("Clear history", width="stretch"):
        try:
            request("DELETE", f"/api/v1/history/{path_id(st.session_state.session_id)}")
            st.session_state.messages = []
            st.success("Conversation cleared")
        except RuntimeError as exc:
            alert_error(exc)
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    prompt = st.chat_input("Ask about a policy, SOP, or claim...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Generating response..."):
                    result = request("POST", "/api/v1/chat/rag" if mode == "RAG" else "/api/v1/chat", {"session_id": st.session_state.session_id, "message": prompt})
                answer = str(result.get("response") or "No response returned.")
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
            except RuntimeError as exc:
                alert_error(exc)

elif page == "Claims":
    claim_id = st.text_input("Claim ID", value="CLM-1004").strip()
    if st.button("Look up claim", disabled=not claim_id):
        st.session_state.claim_data = None
        try:
            st.session_state.claim_data = request("GET", f"/api/v1/claims/{path_id(claim_id)}")
        except RuntimeError as exc:
            alert_error(exc)
    if st.session_state.claim_data and st.session_state.claim_data.get("claim_id") == claim_id:
        with st.expander("Source claim", expanded=True):
            details(st.session_state.claim_data)
    st.markdown("### Start an assessment")
    with st.form("create_assessment"):
        workflow = st.selectbox("Workflow type", ["claim", "dispute"])
        dispute_reason = st.text_area("Dispute reason (required for dispute only)")
        create = st.form_submit_button("Start assessment", type="primary", width="stretch")
    if create:
        if not claim_id:
            st.warning("Enter a claim ID.")
        elif workflow == "dispute" and not dispute_reason.strip():
            st.warning("A dispute reason is required.")
        else:
            try:
                with st.spinner("Preparing preliminary assessment..."):
                    result = request("POST", f"/api/v1/claims/{path_id(claim_id)}/assessments", {"workflow_type": workflow, "dispute_reason": dispute_reason.strip() or None})
                set_assessment(result)
                st.session_state.active_assessment_id = result.get("assessment_id", "")
                st.success("Assessment created. You can now open Human Review.")
            except RuntimeError as exc:
                alert_error(exc)
    if st.session_state.assessment:
        assessment_panel(st.session_state.assessment)

elif page == "Human Review":
    st.markdown("Review the assessment or supply information requested by a reviewer.")
    assessment_id = st.text_input("Assessment ID", key="active_assessment_id").strip()
    if st.button("Load assessment", disabled=not assessment_id):
        try:
            set_assessment(request("GET", f"/api/v1/assessments/{path_id(assessment_id)}"))
        except RuntimeError as exc:
            alert_error(exc)
    data = st.session_state.assessment
    if data and data.get("assessment_id") == assessment_id:
        assessment_panel(data)
        if st.session_state.get("submission_notice"):
            st.success(st.session_state.pop("submission_notice"))
    else:
        data = None
        st.info("Load an assessment to review it.")

    if data:
        action = data.get("next_action")
        review = data.get("review_request") or {}
        review_id = review.get("review_id")
        if action == "submit_review":
            st.markdown("### Submit reviewer decision")
            st.caption(f"Review round {review.get('review_round', 'N/A')} · Review ID: {review_id or 'Not available'}")
            with st.form(f"review_decision_{review_id}"):
                reviewer_id = st.text_input("Reviewer ID", value="REVIEWER-001", key=f"reviewer_{review_id}")
                decision = st.selectbox("Decision", ["approve", "reject", "amend", "request_more_information"], key=f"decision_{review_id}")
                reason = st.text_area("Reason", placeholder="Provide at least 10 characters explaining your decision...", key=f"reason_{review_id}")
                revised = st.selectbox("Revised recommendation (used for amend)", ["recommend_progression", "recommend_rejection", "manual_review", "request_more_information"], key=f"revised_{review_id}")
                suggested_missing = "\n".join(map(str, review.get("missing_information") or []))
                missing_text = st.text_area("Missing information (one item per line; required for request_more_information)", value=suggested_missing, key=f"missing_{review_id}")
                submit = st.form_submit_button("Submit review", type="primary", width="stretch", disabled=not review_id)
            if submit:
                missing = [item.strip() for item in missing_text.splitlines() if item.strip()]
                if not reviewer_id.strip():
                    st.warning("Enter a reviewer ID.")
                elif len(reason.strip()) < 10:
                    st.warning("Please explain the decision in at least 10 characters.")
                elif decision == "request_more_information" and not missing:
                    st.warning("List at least one missing information item.")
                else:
                    payload = {"review_id": review_id, "reviewer_id": reviewer_id.strip(), "decision": decision,
                               "reason": reason.strip(), "revised_recommendation": revised if decision == "amend" else None,
                               "missing_information": missing if decision == "request_more_information" else []}
                    try:
                        with st.spinner("Submitting reviewer decision..."):
                            latest = request("GET", f"/api/v1/assessments/{path_id(assessment_id)}")
                            if latest.get("next_action") != "submit_review" or (latest.get("review_request") or {}).get("review_id") != review_id:
                                set_assessment(latest)
                                st.error("This review request is no longer current. The latest assessment has been loaded.")
                            else:
                                result = request("POST", f"/api/v1/assessments/{path_id(assessment_id)}/reviews", payload)
                                set_assessment(result)
                                st.session_state.submission_notice = "Review submitted successfully."
                                st.rerun()
                    except RuntimeError as exc:
                        alert_error(exc)
        elif action == "submit_information":
            requested = data.get("requested_information") or []
            st.markdown("### Submit requested information")
            st.caption(f"Assessment ID: {assessment_id} · Review round {review.get('review_round', 'N/A')} · Review ID: {review_id or 'Not available'}")
            if requested:
                st.write("**Requested information:**", ", ".join(map(readable, requested)))
            else:
                st.error("No requested information was returned by the backend.")
            st.caption("Select the document names being submitted. This records names only; no files are uploaded.")
            selected = [item for item in requested if st.checkbox(f"Add {readable(item)}", key=f"include_{review_id}_{item}")]
            with st.form(f"information_{review_id}"):
                submit = st.form_submit_button("Submit information", type="primary", width="stretch", disabled=not review_id or not selected)
            if submit:
                try:
                    with st.spinner("Submitting additional information..."):
                        latest = request("GET", f"/api/v1/assessments/{path_id(assessment_id)}")
                        if (latest.get("next_action") != "submit_information"
                                or (latest.get("review_request") or {}).get("review_id") != review_id
                                or latest.get("requested_information") != requested):
                            set_assessment(latest)
                            st.error("This information request is no longer current. The latest assessment has been loaded.")
                        else:
                            result = request("POST", f"/api/v1/assessments/{path_id(assessment_id)}/information",
                                             {"review_id": review_id, "information": selected})
                            set_assessment(result)
                            st.session_state.submission_notice = "Information submitted. A new review request is ready."
                            st.rerun()
                except RuntimeError as exc:
                    alert_error(exc)
        else:
            st.info("This assessment has no pending submission. The current status and final report are shown above.")

elif page == "Audit Trail":
    assessment_id = st.text_input("Assessment ID", key="active_assessment_id").strip()
    if st.button("Load audit trail", disabled=not assessment_id):
        try:
            st.session_state.audit_data = request("GET", f"/api/v1/assessments/{path_id(assessment_id)}/audit")
        except RuntimeError as exc:
            alert_error(exc)
    audit = st.session_state.audit_data
    if audit and audit.get("assessment_id") == assessment_id:
        a, b, c = st.columns(3)
        a.metric("Claim", audit.get("claim_id", "N/A"))
        b.metric("Status", readable(audit.get("status")))
        c.metric("Review decisions", len(audit.get("review_history") or []))
        st.markdown("### Workflow events")
        events = sorted(audit.get("audit_log") or [], key=lambda event: (event.get("timestamp") or event.get("created_at") or "") if isinstance(event, dict) else "")
        if events:
            st.caption(f"{len(events)} events in chronological order · Times shown in UTC")
            for idx, event in enumerate(events, 1):
                event = event if isinstance(event, dict) else {"event": str(event)}
                event_code = event.get("event_type") or event.get("event") or event.get("node") or "workflow_update"
                title, description, tone = AUDIT_EVENT_INFO.get(
                    event_code, (readable(event_code), "Workflow activity was recorded.", "standard")
                )
                timestamp = audit_timestamp(event.get("timestamp") or event.get("created_at"))
                st.markdown(
                    f'<div class="kh-audit-event {tone}">'
                    f'<div class="kh-audit-meta">EVENT {idx:02d} · {escape(timestamp)}</div>'
                    f'<div class="kh-audit-title">{escape(title)}</div>'
                    f'<div class="kh-audit-description">{escape(description)}</div>'
                    "</div>", unsafe_allow_html=True,
                )
                extra = {key: value for key, value in event.items()
                         if key not in {"event", "event_type", "node", "timestamp", "created_at"}}
                if extra:
                    with st.expander(f"Details for event {idx}"):
                        st.json(extra)
        else:
            st.info("No audit events found.")
        st.markdown("### Review history")
        reviews = sorted(audit.get("review_history") or [], key=lambda item: (item.get("timestamp") or item.get("created_at") or "") if isinstance(item, dict) else "")
        if reviews:
            st.caption(f"{len(reviews)} recorded decisions · Times shown in UTC")
            for idx, item in enumerate(reviews, 1):
                item = item if isinstance(item, dict) else {"decision": str(item)}
                decision = str(item.get("decision") or "unknown")
                tone = decision if decision in {"approve", "reject", "request_more_information"} else "standard"
                reviewer = item.get("reviewer_id") or "Unknown reviewer"
                timestamp = audit_timestamp(item.get("timestamp") or item.get("created_at"))
                original = item.get("original_recommendation")
                final = item.get("final_recommendation") or item.get("revised_recommendation")
                recommendation = ""
                if original and final:
                    recommendation = (
                        f'<div class="kh-review-detail"><strong>Recommendation:</strong> '
                        f'{escape(readable(original))} → {escape(readable(final))}</div>'
                    )
                elif final:
                    recommendation = (
                        f'<div class="kh-review-detail"><strong>Recommendation:</strong> '
                        f'{escape(readable(final))}</div>'
                    )
                missing = item.get("requested_information") or (item.get("missing_information") if decision == "request_more_information" else []) or []
                if isinstance(missing, str):
                    missing = [missing]
                missing_text = (
                    f'<div class="kh-review-detail"><strong>Information requested:</strong> '
                    f'{escape(", ".join(readable(value) for value in missing))}</div>'
                    if decision == "request_more_information" and missing else ""
                )
                reason = item.get("reason") or "No reason recorded."
                st.markdown(
                    f'<div class="kh-review-card {tone}">'
                    f'<div class="kh-audit-meta">REVIEW {idx:02d} · {escape(timestamp)} · ID {escape(str(item.get("review_id") or "N/A"))}</div>'
                    f'<div class="kh-review-title">{escape(readable(decision))}</div>'
                    f'<div class="kh-review-detail"><strong>Reviewer:</strong> {escape(str(reviewer))}</div>'
                    f'{recommendation}{missing_text}'
                    f'<div class="kh-review-reason"><strong>Reason:</strong> {escape(str(reason))}</div>'
                    '</div>', unsafe_allow_html=True,
                )
                with st.expander(f"Full record for review {idx}"):
                    st.json(item)
        else:
            st.info("No reviewer decisions recorded yet.")
        st.markdown("### Information submission history")
        information_history = sorted(audit.get("information_history") or [], key=lambda item: item.get("timestamp") or "")
        if information_history:
            for idx, item in enumerate(information_history, 1):
                timestamp = audit_timestamp(item.get("timestamp"))
                supplied = item.get("information") or []
                fields = ", ".join(map(readable, supplied))
                st.markdown(
                    f'<div class="kh-review-card">'
                    f'<div class="kh-audit-meta">SUBMISSION {idx:02d} · {escape(timestamp)} · ID {escape(str(item.get("review_id") or "N/A"))}</div>'
                    f'<div class="kh-review-title">Additional information received</div>'
                    f'<div class="kh-review-detail"><strong>Items:</strong> {escape(fields)}</div>'
                    '</div>', unsafe_allow_html=True,
                )
                with st.expander(f"Submitted information for round {idx}"):
                    st.json(supplied)
        else:
            st.info("No information submissions recorded yet.")
        st.download_button("Download audit JSON", json.dumps(audit, indent=2), file_name=f"audit_{assessment_id}.json", mime="application/json")

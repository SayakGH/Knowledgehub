# KnowledgeHub API

Run the API from the repository root with `uv run uvicorn src.main:app --reload`.
The claim endpoints use the synthetic records in `data/synthetic_db`; the chat
endpoint needs the configured Google GenAI credentials.

## Claims

All routes use the `/api/v1` prefix:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/claims/{claim_id}` | Read a source claim. |
| POST | `/claims/{claim_id}/assessments` | Start an assessment. Body: `{}` or `{"workflow_type":"dispute","dispute_reason":"..."}`. |
| GET | `/assessments/{assessment_id}` | Read the saved assessment and its status. |
| GET | `/assessments/{assessment_id}/audit` | Read saved workflow events and reviewer decisions. |
| POST | `/assessments/{assessment_id}/reviews` | Submit a human review decision. |

For example, start an assessment with:

```bash
curl -X POST http://localhost:8000/api/v1/claims/CLM-1004/assessments \
  -H 'Content-Type: application/json' -d '{}'
```

The response contains `assessment_id`, a preliminary report, a `review_request`,
and `next_action: "submit_review"` while the workflow is paused. Use those IDs
to submit a review:

```bash
curl -X POST http://localhost:8000/api/v1/assessments/ASSESSMENT_ID/reviews \
  -H 'Content-Type: application/json' \
  -d '{"review_id":"REVIEW_ID","reviewer_id":"REVIEWER-001","decision":"approve","reason":"Reviewed the preliminary assessment."}'
```

Supported decisions are `approve`, `reject`, `amend`, `override`, and
`request_more_information`. `amend` and `override` require
`revised_recommendation`; `request_more_information` requires a nonempty
`missing_information` list. A completed review cannot be submitted again.

The audit response contains `audit_log` (timestamped workflow events) and
`review_history` (reviewer decisions). It returns `404` for an unknown
assessment ID.

Evidence retrieval in the existing workflow is a placeholder, so responses
report `evidence_retrieval: "unavailable"` and may request supporting evidence.
`request_more_information` currently ends with status `awaiting_information`;
there is no document submission route yet. Claim data is read only. Run the app
from the repository root because the existing workflow checkpoint path is
relative to the current directory.

## Chat

`POST /api/v1/chat` accepts `{"session_id":"...","message":"..."}`.
`GET /api/v1/history/{session_id}` reads that session's messages, and
`DELETE /api/v1/history/{session_id}` clears them. Chat session IDs and claim
assessment IDs are separate. Chat cannot submit a review decision.

Run the API tests with `.venv/bin/python -m unittest tests.test_api -v`.

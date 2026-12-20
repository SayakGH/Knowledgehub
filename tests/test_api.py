import asyncio
from unittest.mock import patch

import httpx
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

with patch("src.infra.llm.get_llm", return_value=RunnableLambda(
    lambda _: AIMessage(content="unused")
)):
    from src.main import app

from src.services import claim_service
from src.workflow import graph as graph_module


class ApiClient:
    def request(self, method, path, **kwargs):
        async def send():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(send())

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)


@pytest.fixture
def client(monkeypatch):
    # Keep each test independent and avoid AI calls or persistent assessment writes.
    with patch("src.workflow.nodes.SyncRetrievalService") as retrieval:
        retrieval.return_value.retrieve.return_value = []
        with patch("src.workflow.specialist.get_llm", side_effect=RuntimeError("LLM unavailable in tests")):
            with patch.object(graph_module, "checkpointer", InMemorySaver()):
                graph = graph_module.create_graph()
            monkeypatch.setattr(claim_service, "assessment_graph", graph)
            yield ApiClient()


def create_assessment(client, claim_id='CLM-1004', payload=None):
    return client.post(f'/api/v1/claims/{claim_id}/assessments', json=payload or {})


def review(client, assessment, decision='approve', **extra):
    payload = {
        'review_id': assessment['review_request']['review_id'],
        'reviewer_id': 'REVIEWER-001',
        'decision': decision,
        'reason': 'Reviewed the preliminary assessment.',
        **extra,
    }
    return client.post(f"/api/v1/assessments/{assessment['assessment_id']}/reviews", json=payload)


def test_claim_lookup_and_missing_claim(client):
    response = client.get('/api/v1/claims/CLM-1004')
    assert response.status_code == 200
    assert response.json()['claim_id'] == 'CLM-1004'
    assert client.get('/api/v1/claims/UNKNOWN').status_code == 404
    assert create_assessment(client, 'UNKNOWN').status_code == 404


def test_assessment_pause_review_and_duplicate_rejection(client):
    response = create_assessment(client)
    assert response.status_code == 201
    assessment = response.json()
    assert assessment['status'] == 'pending_human_review'
    assert assessment['next_action'] == 'submit_review'
    assert assessment['evidence_retrieval'] == 'unavailable'
    assert 'supporting_evidence' in assessment['preliminary_report']['missing_information']
    fetched = client.get(f"/api/v1/assessments/{assessment['assessment_id']}")
    assert fetched.status_code == 200
    assert fetched.json()['review_request']['review_id'] == assessment['review_request']['review_id']
    reviewed = review(client, assessment)
    assert reviewed.status_code == 200
    assert reviewed.json()['status'] == 'review_approved'
    assert reviewed.json()['final_report'] is not None
    assert reviewed.json()['next_action'] is None
    assert review(client, assessment).status_code == 409


def test_review_validation_and_assessment_isolation(client):
    first = create_assessment(client).json()
    second = create_assessment(client, 'CLM-1002').json()
    assert first['assessment_id'] != second['assessment_id']
    assert client.get('/api/v1/assessments/unknown').status_code == 404
    bad_id = review(client, first, review_id='wrong')
    assert bad_id.status_code == 409
    missing_revision = review(client, first, decision='amend')
    assert missing_revision.status_code == 422
    removed_override = review(client, first, decision='override', revised_recommendation='manual_review')
    assert removed_override.status_code == 422
    missing_information = review(client, first, decision='request_more_information')
    assert missing_information.status_code == 422
    amended = review(client, first, decision='amend', revised_recommendation='manual_review')
    assert amended.status_code == 200
    assert amended.json()['final_report']['final_recommendation'] == 'manual_review'
    still_pending = client.get(f"/api/v1/assessments/{second['assessment_id']}")
    assert still_pending.json()['status'] == 'pending_human_review'
    rejected = review(client, second, decision='reject')
    assert rejected.json()['status'] == 'review_rejected'


def test_repeated_information_rounds(client):
    assessment = create_assessment(client).json()
    assessment_id = assessment['assessment_id']
    original_review_id = assessment['review_request']['review_id']

    for round_number in (1, 2):
        item = f'item_{round_number}'
        requested = review(client, assessment, decision='request_more_information', missing_information=[item])
        assert requested.status_code == 200
        assessment = requested.json()
        assert assessment['assessment_id'] == assessment_id
        assert assessment['next_action'] == 'submit_information'
        assert assessment['requested_information'] == [item]
        assert assessment['review_request']['review_round'] == round_number

        path = f'/api/v1/assessments/{assessment_id}/information'
        old_review = client.post(path, json={'review_id': 'outdated', 'information': [item]})
        assert old_review.status_code == 409
        missing = client.post(path, json={'review_id': assessment['review_request']['review_id'], 'information': ['wrong']})
        assert missing.status_code == 422
        submitted = client.post(path, json={'review_id': assessment['review_request']['review_id'], 'information': [item]})
        assert submitted.status_code == 200
        assessment = submitted.json()
        assert assessment['next_action'] == 'submit_review'
        assert assessment['review_request']['review_round'] == round_number + 1
        assert assessment['review_request']['review_id'] != original_review_id
        assert item in assessment['submitted_information']
        assert review(client, assessment, review_id=original_review_id).status_code == 409

    finalized = review(client, assessment, decision='amend', revised_recommendation='manual_review')
    assert finalized.status_code == 200
    assert finalized.json()['next_action'] is None
    assert finalized.json()['final_report']['final_recommendation'] == 'manual_review'
    audit = client.get(f'/api/v1/assessments/{assessment_id}/audit').json()
    assert len(audit['review_history']) == 3
    assert len(audit['information_history']) == 2
    assert [event['event'] for event in audit['audit_log']].count('review_request_created') == 3


def test_partial_information_submission(client):
    assessment = create_assessment(client).json()
    requested = review(client, assessment, decision='request_more_information',
                       missing_information=['inspection_report', 'police_report']).json()
    assessment_id = requested['assessment_id']
    path = f'/api/v1/assessments/{assessment_id}/information'
    review_id = requested['review_request']['review_id']

    assert client.post(path, json={'review_id': review_id, 'information': []}).status_code == 422
    assert client.post(path, json={'review_id': review_id, 'information': {'inspection_report': 'Collected'}}).status_code == 422
    assert client.post(path, json={'review_id': review_id, 'information': ['unrequested']}).status_code == 422
    response = client.post(path, json={'review_id': review_id, 'information': ['inspection_report']})
    assert response.status_code == 200
    updated = response.json()
    assert updated['next_action'] == 'submit_review'
    assert updated['submitted_information'] == ['inspection_report']
    assert 'police_report' in updated['preliminary_report']['missing_information']
    assert 'inspection_report' not in updated['preliminary_report']['missing_information']
    assert updated['review_request']['review_id'] != review_id
    audit = client.get(f'/api/v1/assessments/{assessment_id}/audit').json()
    assert audit['information_history'][0]['information'] == ['inspection_report']


def test_dispute_and_information_request(client):
    invalid = create_assessment(client, payload={'workflow_type': 'dispute'})
    assert invalid.status_code == 422
    dispute = create_assessment(client, payload={'workflow_type': 'dispute', 'dispute_reason': 'The estimate is contested'})
    assert dispute.status_code == 201
    assessment = dispute.json()
    assert assessment['workflow_type'] == 'dispute'
    result = review(client, assessment, decision='request_more_information', missing_information=['inspection_report'])
    assert result.status_code == 200
    assert result.json()['status'] == 'awaiting_information'
    assert result.json()['next_action'] == 'submit_information'
    assert result.json()['requested_information'] == ['inspection_report']


def test_audit_endpoint_before_and_after_review(client):
    assert client.get('/api/v1/assessments/unknown/audit').status_code == 404
    assessment = create_assessment(client).json()
    path = f"/api/v1/assessments/{assessment['assessment_id']}/audit"
    pending = client.get(path)
    assert pending.status_code == 200
    assert pending.json()['assessment_id'] == assessment['assessment_id']
    assert pending.json()['status'] == 'pending_human_review'
    assert 'policy_specialist_completed' in [event['event'] for event in pending.json()['audit_log']]
    assert pending.json()['review_history'] == []
    assert review(client, assessment).status_code == 200
    reviewed = client.get(path)
    assert reviewed.status_code == 200
    assert reviewed.json()['status'] == 'review_approved'
    assert reviewed.json()['review_history'][0]['review_id'] == assessment['review_request']['review_id']
    assert 'assessment_report_generated' in [event['event'] for event in reviewed.json()['audit_log']]


def test_chat_contract_without_provider_or_database_writes(client):

    async def fake_response(session_id, message):
        return f'reply to {message}'
    with patch('src.api.routes.generate_response', side_effect=fake_response):
        response = client.post('/api/v1/chat', json={'session_id': 'session-1', 'message': 'hello'})
    assert response.status_code == 200
    assert response.json() == {'session_id': 'session-1', 'response': 'reply to hello'}
    assert client.post('/api/v1/chat', json={'session_id': ' ', 'message': 'hello'}).status_code == 422


def test_history_routes_without_database_writes(client):

    class Message:
        type = 'human'

        def text(self):
            return 'hello'

    async def messages(session_id):
        return [Message()]

    async def clear(session_id):
        return True
    with patch('src.api.routes.get_all_messages', side_effect=messages):
        response = client.get('/api/v1/history/session-1')
    assert response.status_code == 200
    assert response.json()['messages'] == [{'role': 'human', 'content': 'hello'}]
    with patch('src.api.routes.clear_session_history', side_effect=clear):
        response = client.request('DELETE', '/api/v1/history/session-1')
    assert response.status_code == 200

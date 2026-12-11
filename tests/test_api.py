import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from langgraph.checkpoint.sqlite import SqliteSaver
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
        async def call():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, path, **kwargs)

        return asyncio.run(call())

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)


class ClaimsApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.connection = sqlite3.connect(
            Path(self.temp_dir.name) / "checkpoint.db", check_same_thread=False
        )
        with patch.object(graph_module, "checkpointer", SqliteSaver(self.connection)):
            self.graph = graph_module.create_graph()
        self.graph_patch = patch.object(claim_service, "assessment_graph", self.graph)
        self.graph_patch.start()
        self.client = ApiClient()

    def tearDown(self):
        self.graph_patch.stop()
        self.connection.close()
        self.temp_dir.cleanup()

    def create_assessment(self, claim_id="CLM-1004", payload=None):
        return self.client.post(
            f"/api/v1/claims/{claim_id}/assessments", json=payload or {}
        )

    def review(self, assessment, decision="approve", **extra):
        payload = {
            "review_id": assessment["review_request"]["review_id"],
            "reviewer_id": "REVIEWER-001",
            "decision": decision,
            "reason": "Reviewed the preliminary assessment.",
            **extra,
        }
        return self.client.post(
            f"/api/v1/assessments/{assessment['assessment_id']}/reviews", json=payload
        )

    def test_claim_lookup_and_missing_claim(self):
        response = self.client.get("/api/v1/claims/CLM-1004")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["claim_id"], "CLM-1004")
        self.assertEqual(self.client.get("/api/v1/claims/UNKNOWN").status_code, 404)
        self.assertEqual(self.create_assessment("UNKNOWN").status_code, 404)

    def test_assessment_pause_review_and_duplicate_rejection(self):
        response = self.create_assessment()
        self.assertEqual(response.status_code, 201)
        assessment = response.json()
        self.assertEqual(assessment["status"], "pending_human_review")
        self.assertEqual(assessment["next_action"], "submit_review")
        self.assertEqual(assessment["evidence_retrieval"], "unavailable")
        self.assertIn("supporting_evidence", assessment["preliminary_report"]["missing_information"])

        fetched = self.client.get(f"/api/v1/assessments/{assessment['assessment_id']}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["review_request"]["review_id"], assessment["review_request"]["review_id"])

        reviewed = self.review(assessment)
        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(reviewed.json()["status"], "review_approved")
        self.assertIsNotNone(reviewed.json()["final_report"])
        self.assertIsNone(reviewed.json()["next_action"])
        self.assertEqual(self.review(assessment).status_code, 409)

    def test_review_validation_and_assessment_isolation(self):
        first = self.create_assessment().json()
        second = self.create_assessment("CLM-1002").json()
        self.assertNotEqual(first["assessment_id"], second["assessment_id"])
        self.assertEqual(self.client.get("/api/v1/assessments/unknown").status_code, 404)

        bad_id = self.review(first, review_id="wrong")
        self.assertEqual(bad_id.status_code, 409)
        missing_revision = self.review(first, decision="amend")
        self.assertEqual(missing_revision.status_code, 422)
        missing_information = self.review(first, decision="request_more_information")
        self.assertEqual(missing_information.status_code, 422)

        amended = self.review(first, decision="amend", revised_recommendation="manual_review")
        self.assertEqual(amended.status_code, 200)
        self.assertEqual(amended.json()["final_report"]["final_recommendation"], "manual_review")
        still_pending = self.client.get(f"/api/v1/assessments/{second['assessment_id']}")
        self.assertEqual(still_pending.json()["status"], "pending_human_review")
        rejected = self.review(second, decision="reject")
        self.assertEqual(rejected.json()["status"], "review_rejected")

    def test_dispute_and_information_request(self):
        invalid = self.create_assessment(payload={"workflow_type": "dispute"})
        self.assertEqual(invalid.status_code, 422)
        dispute = self.create_assessment(payload={
            "workflow_type": "dispute", "dispute_reason": "The estimate is contested"
        })
        self.assertEqual(dispute.status_code, 201)
        assessment = dispute.json()
        self.assertEqual(assessment["workflow_type"], "dispute")
        result = self.review(
            assessment, decision="request_more_information",
            missing_information=["inspection_report"],
        )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["status"], "awaiting_information")
        self.assertIn("inspection_report", result.json()["final_report"]["missing_information"])

    def test_audit_endpoint_before_and_after_review(self):
        self.assertEqual(self.client.get("/api/v1/assessments/unknown/audit").status_code, 404)
        assessment = self.create_assessment().json()
        path = f"/api/v1/assessments/{assessment['assessment_id']}/audit"

        pending = self.client.get(path)
        self.assertEqual(pending.status_code, 200)
        self.assertEqual(pending.json()["assessment_id"], assessment["assessment_id"])
        self.assertEqual(pending.json()["status"], "pending_human_review")
        self.assertIn("policy_specialist_completed", [
            event["event"] for event in pending.json()["audit_log"]
        ])
        self.assertEqual(pending.json()["review_history"], [])

        self.assertEqual(self.review(assessment).status_code, 200)
        reviewed = self.client.get(path)
        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(reviewed.json()["status"], "review_approved")
        self.assertEqual(reviewed.json()["review_history"][0]["review_id"],
                         assessment["review_request"]["review_id"])
        self.assertIn("assessment_report_generated", [
            event["event"] for event in reviewed.json()["audit_log"]
        ])


class ChatCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.client = ApiClient()

    def test_chat_contract_without_provider_or_database_writes(self):
        async def fake_response(session_id, message):
            return f"reply to {message}"

        with patch("src.api.routes.generate_response", side_effect=fake_response):
            response = self.client.post(
                "/api/v1/chat", json={"session_id": "session-1", "message": "hello"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "session_id": "session-1", "response": "reply to hello"
        })
        self.assertEqual(self.client.post(
            "/api/v1/chat", json={"session_id": " ", "message": "hello"}
        ).status_code, 422)

    def test_history_routes_without_database_writes(self):
        class Message:
            type = "human"

            def text(self):
                return "hello"

        async def messages(session_id):
            return [Message()]

        async def clear(session_id):
            return True

        with patch("src.api.routes.get_all_messages", side_effect=messages):
            response = self.client.get("/api/v1/history/session-1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["messages"], [{"role": "human", "content": "hello"}])

        with patch("src.api.routes.clear_session_history", side_effect=clear):
            response = self.client.request("DELETE", "/api/v1/history/session-1")
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()

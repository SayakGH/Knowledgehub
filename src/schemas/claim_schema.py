from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from src.schemas.review import ReviewDecision


class AssessmentCreate(BaseModel):
    workflow_type: Literal["claim", "dispute"] = "claim"
    dispute_reason: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def check_dispute_reason(self):
        if self.workflow_type == "dispute" and not (self.dispute_reason or "").strip():
            raise ValueError("dispute_reason is required for a dispute")
        return self


class ReviewSubmission(ReviewDecision):
    @model_validator(mode="after")
    def check_decision_fields(self):
        if self.decision in {"amend", "override"} and not self.revised_recommendation:
            raise ValueError("revised_recommendation is required for amend or override")
        if self.decision == "request_more_information" and not self.missing_information:
            raise ValueError("missing_information is required when requesting information")
        return self


class AssessmentResponse(BaseModel):
    assessment_id: str
    claim_id: str
    workflow_type: Literal["claim", "dispute"]
    status: str
    preliminary_report: dict[str, Any] | None = None
    review_request: dict[str, Any] | None = None
    final_report: dict[str, Any] | None = None
    errors: list[str] = Field(default_factory=list)
    next_action: Literal["submit_review"] | None = None
    evidence_retrieval: Literal["available", "unavailable"] = "unavailable"


class AssessmentAuditResponse(BaseModel):
    assessment_id: str
    claim_id: str
    status: str
    audit_log: list[dict[str, Any]] = Field(default_factory=list)
    review_history: list[dict[str, Any]] = Field(default_factory=list)

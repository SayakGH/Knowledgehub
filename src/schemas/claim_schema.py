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
        if self.decision == "amend" and not self.revised_recommendation:
            raise ValueError("revised_recommendation is required for amend")
        if self.decision == "request_more_information":
            self.missing_information = list(dict.fromkeys(
                item.strip() for item in self.missing_information if item.strip()
            ))
            if not self.missing_information:
                raise ValueError("missing_information is required when requesting information")
        return self


class InformationSubmission(BaseModel):
    review_id: str = Field(min_length=1)
    information: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_information(self):
        if any(not item.strip() for item in self.information):
            raise ValueError("Information items cannot be empty")
        self.information = list(dict.fromkeys(item.strip() for item in self.information))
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
    next_action: Literal["submit_review", "submit_information"] | None = None
    requested_information: list[str] = Field(default_factory=list)
    submitted_information: list[str] = Field(default_factory=list)
    evidence_retrieval: Literal["available", "unavailable"] = "unavailable"


class AssessmentAuditResponse(BaseModel):
    assessment_id: str
    claim_id: str
    status: str
    audit_log: list[dict[str, Any]] = Field(default_factory=list)
    review_history: list[dict[str, Any]] = Field(default_factory=list)
    information_history: list[dict[str, Any]] = Field(default_factory=list)

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

class ReviewDecision(BaseModel):

    review_id: str

    decision: Literal[
    "approve",
    "reject",
    "amend",
    "override",
    "request_more_information"
    ]
    
    reviewer_id: str = Field(min_length=1)

    reason: str = Field(min_length=10)

    revised_recommendation: Literal[
        "recommend_progression",
        "recommend_rejection",
        "manual_review",
        "request_more_information"
    ] | None = None

    missing_information: list[str] = Field(
        default_factory=list
    )
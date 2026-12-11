from pydantic import BaseModel,Field
from typing import Literal

class EvidenceSpecialistOutput(BaseModel):

    summary: str = Field(
        description="Summary of the retrieved evidence"
    )

    findings: list[str] = Field(
        description="Important observations from the evidence"
    )

    missing_information: list[str] = Field(
        description="Information that appears to be missing"
    )

    citations: list[str] = Field(
        description="Evidence IDs supporting the findings"
    )

    requires_manual_review: bool = Field(
        description="Whether the evidence requires human review"
    )


class DisputeSpecialistOutput(BaseModel):

    summary: str = Field(
        description="Summary of the claim dispute"
    )

    findings: list[str] = Field(
        description="Important findings related to the dispute"
    )

    dispute_validity: str = Field(
        description="Whether the dispute is supported, unsupported, or inconclusive based on available evidence"
    )

    missing_information: list[str] = Field(
        description="Additional information required to resolve the dispute"
    )

    recommendations: list[str] = Field(
        description="Recommended actions for resolving the dispute"
    )

    requires_manual_review: bool = Field(
        description="Whether the dispute requires human review"
    )
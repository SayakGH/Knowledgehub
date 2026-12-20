from fastapi import APIRouter, HTTPException
from langchain_google_genai._common import GoogleGenerativeAIError

from src.schemas.claim_schema import (
    AssessmentAuditResponse,
    AssessmentCreate,
    AssessmentResponse,
    ReviewSubmission,
    InformationSubmission,
)
from src.services.claim_service import (
    AssessmentNotFound,
    ClaimNotFound,
    ReviewConflict,
    get_assessment,
    get_assessment_audit,
    get_claim,
    start_assessment,
    submit_review,
    submit_information,
)


router = APIRouter(tags=["Claims"])


@router.get("/claims/{claim_id}")
async def claim_details(claim_id: str):
    try:
        return get_claim(claim_id)
    except ClaimNotFound:
        raise HTTPException(status_code=404, detail="Claim not found") from None


@router.post("/claims/{claim_id}/assessments", response_model=AssessmentResponse, status_code=201)
def create_assessment(claim_id: str, request: AssessmentCreate):
    try:
        return start_assessment(claim_id, request)
    except ClaimNotFound:
        raise HTTPException(status_code=404, detail="Claim not found") from None
    except GoogleGenerativeAIError:
        raise HTTPException(
            status_code=502,
            detail="Evidence embedding service failed or timed out. Check server logs and retry.",
        ) from None


@router.get("/assessments/{assessment_id}", response_model=AssessmentResponse)
async def assessment_details(assessment_id: str):
    try:
        return get_assessment(assessment_id)
    except AssessmentNotFound:
        raise HTTPException(status_code=404, detail="Assessment not found") from None


@router.get("/assessments/{assessment_id}/audit", response_model=AssessmentAuditResponse)
async def assessment_audit(assessment_id: str):
    try:
        return get_assessment_audit(assessment_id)
    except AssessmentNotFound:
        raise HTTPException(status_code=404, detail="Assessment not found") from None


@router.post("/assessments/{assessment_id}/reviews", response_model=AssessmentResponse)
async def review_assessment(assessment_id: str, request: ReviewSubmission):
    try:
        return submit_review(assessment_id, request)
    except AssessmentNotFound:
        raise HTTPException(status_code=404, detail="Assessment not found") from None
    except ReviewConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post(
    "/assessments/{assessment_id}/information",
    response_model=AssessmentResponse
)
def provide_information(
    assessment_id: str,
    request: InformationSubmission
):
    try:
        return submit_information(assessment_id, request)
    except AssessmentNotFound:
        raise HTTPException(status_code=404, detail="Assessment not found") from None
    except ReviewConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

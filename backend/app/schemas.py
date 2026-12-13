from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: str = "Citizen"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    role: str = "Citizen"
    created_at: datetime
    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class DocumentResponse(BaseModel):
    id: UUID
    filename: str
    file_size: int | None = None
    status: str
    document_type: str | None
    classification_confidence: float | None = 0.90
    low_confidence: bool = False
    court_name: str | None = None
    case_number: str | None = None
    cnr_number: str | None = None
    disposition: str | None = None
    risk_level: str | None
    risk_score: int | None = None
    summary: str | None
    created_at: datetime
    model_config = {"from_attributes": True}


class DocumentDetailResponse(BaseModel):
    id: UUID
    filename: str
    file_size: int | None = None
    file_hash: str | None = None
    status: str
    document_type: str | None
    classification_confidence: float | None = 0.90
    low_confidence: bool = False
    court_name: str | None
    case_number: str | None
    cnr_number: str | None = None
    disposition: str | None = None
    filing_date: str | None
    judgment_date: str | None
    judge_details: str | None
    parties: list[str] = []
    advocates: dict = {}
    statutory_provisions: list[str] = []
    dates: list[str] = []
    summary: str | None
    clause_breakdown: list[dict] = []
    identified_deadlines: list[dict] = []
    required_actions: list[str] = []
    risk_score: int | None = 20
    risk_level: str | None = "Low"
    risk_factors: list[str] = []
    created_at: datetime
    model_config = {"from_attributes": True}


class QuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class AnswerResponse(BaseModel):
    answer: str
    sources: list[dict | str] = []
    engine: str | None = None


class ChatInteractionResponse(BaseModel):
    id: UUID
    document_id: UUID
    query_text: str
    answer: str
    sources: list = []
    created_at: datetime
    model_config = {"from_attributes": True}


class ValidationResponse(BaseModel):
    valid: bool = True
    file_hash: str
    filename: str
    file_size: int
    document_type: str
    classification_confidence: float = 0.90
    low_confidence: bool = False
    processing_mode: str
    cleaned_text_preview: str
    court_name: str | None
    case_number: str | None
    cnr_number: str | None = None
    disposition: str | None = None
    filing_date: str | None = None
    judgment_date: str | None = None
    judge_details: str | None = None
    dates: list[str] = []
    parties: list[str] = []
    advocates: dict = {}
    statutory_provisions: list[str] = []
    warnings: list[str] = []

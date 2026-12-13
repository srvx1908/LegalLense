import os
from pathlib import Path
from uuid import UUID, uuid4
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, engine, get_db
from .models import ChatInteraction, Document, User
from .schemas import (
    AnswerResponse,
    ChatInteractionResponse,
    DocumentDetailResponse,
    DocumentResponse,
    LoginRequest,
    QuestionRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    ValidationResponse,
)
from .security import create_access_token, current_user, hash_password, verify_password
from .services.ai import answer_rag_question, generate_insights
from .services.documents import validate_and_process, validate_upload
from .services.retrieval import delete_document_embeddings, index_document, retrieve

app = FastAPI(
    title="LegalLens AI - Indian Court Document Explainer API",
    version="1.0.0",
    description="Backend API for LegalLens AI: automated court document parsing, legal NER, AI risk evaluation, and RAG Q&A.",
)

# CORS Middleware
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "LegalLens AI Platform",
        "chroma_mode": settings.chroma_mode,
        "database": settings.database_url.split(":")[0],
    }


# --- Authentication Endpoints ---

@app.post("/api/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account already exists for this email address.",
        )
    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user}


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email address or password.",
        )
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user}


@app.get("/api/auth/me", response_model=UserResponse)
def me(user: User = Depends(current_user)):
    return user


# --- Document Processing Endpoints ---

@app.post("/api/documents/validate-process", response_model=ValidationResponse)
async def validate_and_process_preview(file: UploadFile = File(...)):
    """Pre-flight validation endpoint verifying file integrity and legal classification before full upload."""
    payload, filename = await validate_upload(file)
    result = validate_and_process(payload, filename)
    return {
        "valid": True,
        "file_hash": result.sha256,
        "filename": filename,
        "file_size": result.file_size,
        "document_type": result.document_type,
        "classification_confidence": result.classification_confidence,
        "low_confidence": result.low_confidence,
        "processing_mode": result.processing_mode,
        "cleaned_text_preview": result.text[:800],
        "court_name": result.court_name,
        "case_number": result.case_number,
        "cnr_number": result.cnr_number,
        "disposition": result.disposition,
        "filing_date": result.filing_date,
        "judgment_date": result.judgment_date,
        "judge_details": result.judge_details,
        "dates": result.dates,
        "parties": result.parties,
        "advocates": result.advocates,
        "statutory_provisions": result.statutory_provisions,
        "warnings": result.warnings,
    }


@app.post("/api/documents", response_model=DocumentDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """
    End-to-end ingestion pipeline:
    Validates file -> Extracts text & OCR -> KanoonGPT Model Classification ->
    Extracts Metadata & Clauses -> Generates AI Summaries & Risk Scoring ->
    Indexes Vector Embeddings (ChromaDB) -> Persists to Relational DB.
    """
    payload, safe_name = await validate_upload(file)
    processed = validate_and_process(payload, safe_name)

    # Duplicate check: check if user already uploaded this exact file
    existing = db.scalar(
        select(Document).where(
            Document.owner_id == user.id,
            Document.file_hash == processed.sha256,
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You have already uploaded this exact document ('{existing.filename}'). Please view it in your Document History.",
        )

    # Persist file to uploads directory
    saved_filename = f"{uuid4()}-{safe_name}"
    file_path = settings.upload_path / saved_filename
    file_path.write_bytes(payload)

    # AI Processing & Risk Assessment
    insights = generate_insights(processed.text, processed.document_type)

    doc_id = uuid4()
    document = Document(
        id=doc_id,
        owner_id=user.id,
        filename=safe_name,
        file_path=str(file_path),
        file_size=processed.file_size,
        file_hash=processed.sha256,
        content_type=file.content_type or "application/pdf",
        status="processed",
        document_type=processed.document_type,
        classification_confidence=processed.classification_confidence,
        low_confidence=processed.low_confidence,
        court_name=processed.court_name,
        case_number=processed.case_number,
        cnr_number=processed.cnr_number,
        disposition=processed.disposition,
        filing_date=processed.filing_date,
        judgment_date=processed.judgment_date,
        judge_details=processed.judge_details,
        parties=processed.parties,
        advocates=processed.advocates,
        statutory_provisions=processed.statutory_provisions,
        dates=processed.dates,
        extracted_text=processed.text,
        summary=insights["summary"],
        clause_breakdown=processed.clause_segments,
        identified_deadlines=insights["identified_deadlines"],
        required_actions=insights["required_actions"],
        risk_score=insights["risk_score"],
        risk_level=insights["risk_level"],
        risk_factors=insights["risk_factors"],
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    # Index into ChromaDB vector store
    try:
        index_document(str(document.id), processed.text)
    except Exception as e:
        document.status = "processed_without_retrieval"
        db.commit()
        db.refresh(document)

    return document


@app.get("/api/documents", response_model=list[DocumentResponse])
def get_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Retrieves all documents uploaded by the authenticated user."""
    stmt = select(Document).where(Document.owner_id == user.id).order_by(Document.created_at.desc())
    return list(db.scalars(stmt))


@app.get("/api/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document_details(document_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Retrieves full case details, clause breakdowns, summaries, and risk evaluations for a document."""
    document = db.get(Document, document_id)
    if not document or document.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return document


@app.delete("/api/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Deletes a document, its physical file, chat interactions, and vector embeddings."""
    document = db.get(Document, document_id)
    if not document or document.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    # Remove vector embeddings
    delete_document_embeddings(str(document.id))

    # Remove physical file if exists
    if document.file_path and os.path.exists(document.file_path):
        try:
            os.remove(document.file_path)
        except Exception:
            pass

    db.delete(document)
    db.commit()
    return None


# --- RAG Question Answering Endpoints ---

@app.post("/api/documents/{document_id}/questions", response_model=AnswerResponse)
def ask_question(
    document_id: UUID,
    payload: QuestionRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """
    RAG-backed Question Answering:
    Retrieves semantic chunks from ChromaDB and generates grounded plain-language explanations
    with clause citations using Google Gemini free model configured in .env (with offline RAG fallback).
    """
    document = db.get(Document, document_id)
    if not document or document.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    chunks = retrieve(str(document_id), payload.question, n_results=4)
    
    # Generate grounded response with Google Gemini / RAG engine
    result = answer_rag_question(
        payload.question,
        chunks,
        document_metadata={
            "court_name": document.court_name,
            "case_number": document.case_number,
            "document_type": document.document_type,
            "cnr_number": document.cnr_number,
            "disposition": document.disposition,
        },
    )

    # Save interaction log
    interaction = ChatInteraction(
        user_id=user.id,
        document_id=document.id,
        query_text=payload.question,
        answer=result["answer"],
        sources=chunks,
    )
    db.add(interaction)
    db.commit()

    return result


@app.get("/api/documents/{document_id}/chat", response_model=list[ChatInteractionResponse])
def get_chat_history(
    document_id: UUID,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Retrieves previous Q&A conversation history for the specified document."""
    document = db.get(Document, document_id)
    if not document or document.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    stmt = select(ChatInteraction).where(
        ChatInteraction.document_id == document.id,
        ChatInteraction.user_id == user.id,
    ).order_by(ChatInteraction.created_at.asc())
    
    return list(db.scalars(stmt))

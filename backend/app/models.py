from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(40), default="Citizen")  # Citizen, Researcher, Student, Admin
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    documents: Mapped[list["Document"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    chat_logs: Mapped[list["ChatInteraction"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    content_type: Mapped[str] = mapped_column(String(100), default="application/pdf")
    status: Mapped[str] = mapped_column(String(40), default="processed")  # processed, failed, processed_without_retrieval
    
    # KanoonGPT-Powered Classification & Diagnostics (SRS FR1, FR3, FR8)
    document_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    classification_confidence: Mapped[float | None] = mapped_column(Float, default=0.90)
    low_confidence: Mapped[bool | None] = mapped_column(Boolean, default=False)
    
    # Extracted Legal Metadata (KanoonGPT Schema & SRS Table 12 D2)
    court_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    case_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cnr_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    disposition: Mapped[str | None] = mapped_column(String(100), nullable=True)
    filing_date: Mapped[str | None] = mapped_column(String(80), nullable=True)
    judgment_date: Mapped[str | None] = mapped_column(String(80), nullable=True)
    judge_details: Mapped[str | None] = mapped_column(String(255), nullable=True)
    parties: Mapped[list | None] = mapped_column(JSON, default=list)
    advocates: Mapped[dict | None] = mapped_column(JSON, default=dict)
    statutory_provisions: Mapped[list | None] = mapped_column(JSON, default=list)
    dates: Mapped[list | None] = mapped_column(JSON, default=list)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Summaries & Explanations (SRS Table 12 D3)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    clause_breakdown: Mapped[list | None] = mapped_column(JSON, default=list)
    identified_deadlines: Mapped[list | None] = mapped_column(JSON, default=list)
    required_actions: Mapped[list | None] = mapped_column(JSON, default=list)
    risk_score: Mapped[int | None] = mapped_column(Integer, default=20)
    risk_level: Mapped[str | None] = mapped_column(String(20), default="Low")
    risk_factors: Mapped[list | None] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    owner: Mapped[User] = relationship(back_populates="documents")
    chat_logs: Mapped[list["ChatInteraction"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class ChatInteraction(Base):
    __tablename__ = "chat_interactions"
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"), index=True)
    query_text: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[list | None] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped[User] = relationship(back_populates="chat_logs")
    document: Mapped[Document] = relationship(back_populates="chat_logs")

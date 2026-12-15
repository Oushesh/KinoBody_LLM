import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _uuid() -> str:
    return str(uuid.uuid4())


class Video(Base):
    __tablename__ = "videos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    platform: Mapped[str] = mapped_column(String(32), default="youtube")
    external_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    title: Mapped[str] = mapped_column(Text, default="Untitled Video")
    channel: Mapped[str] = mapped_column(String(256), default="")
    thumbnail_url: Mapped[str] = mapped_column(Text, default="")
    duration_sec: Mapped[int] = mapped_column(Integer, default=0)
    transcript_source: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary_flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    claims: Mapped[list["Claim"]] = relationship(
        back_populates="video", cascade="all, delete-orphan", order_by="Claim.start_sec"
    )
    jobs: Mapped[list["Job"]] = relationship(
        back_populates="video", cascade="all, delete-orphan", order_by="Job.created_at.desc()"
    )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="queued")
    current_stage: Mapped[str] = mapped_column(String(128), default="Queued")
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    video: Mapped["Video"] = relationship(back_populates="jobs")


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_sec: Mapped[int] = mapped_column(Integer, default=0)
    end_sec: Mapped[int] = mapped_column(Integer, default=0)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    exact_quote: Mapped[str] = mapped_column(Text, default="")
    intervention: Mapped[str] = mapped_column(String(256), default="")
    outcome: Mapped[str] = mapped_column(String(256), default="")
    cited_study_hint: Mapped[str] = mapped_column(Text, default="")

    verdict: Mapped[str] = mapped_column(String(64), default="pending")
    evidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    creator_accuracy_score: Mapped[float] = mapped_column(Float, default=0.0)
    overall_explanation: Mapped[str] = mapped_column(Text, default="")
    rubric_7_categories: Mapped[dict] = mapped_column(JSON, default=dict)

    video: Mapped["Video"] = relationship(back_populates="claims")
    study_links: Mapped[list["ClaimStudy"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )


class Study(Base):
    __tablename__ = "studies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pmid: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    doi: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    nct_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[str] = mapped_column(Text, default="")
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    journal: Mapped[str] = mapped_column(String(256), default="")
    study_type: Mapped[str] = mapped_column(String(128), default="")
    sample_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    citation_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    abstract: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    is_open_access: Mapped[bool] = mapped_column(default=False)
    source: Mapped[str] = mapped_column(String(32), default="pubmed")

    claim_links: Mapped[list["ClaimStudy"]] = relationship(back_populates="study")


class ClaimStudy(Base):
    __tablename__ = "claim_studies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    study_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("studies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(32), default="supports")
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)

    claim: Mapped["Claim"] = relationship(back_populates="study_links")
    study: Mapped["Study"] = relationship(back_populates="claim_links")

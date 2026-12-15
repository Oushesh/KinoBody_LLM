from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# 7-Category Scientific Evaluation Rubric Schemas
# ---------------------------------------------------------------------------

EvidenceLadderTier = Literal[
    "meta_analysis",
    "human_rct",
    "observational_cohort",
    "case_control_cross_sectional",
    "animal_in_vivo",
    "in_vitro_cell",
    "anecdote_or_none",
]

CausalityStatus = Literal[
    "proven_causal",
    "strong_observational",
    "correlation_only",
    "mechanistic_speculation",
    "no_evidence",
]

RiskFramingType = Literal[
    "absolute_shown",
    "relative_only_misleading",
    "not_applicable_continuous",
    "not_reported",
]

StatisticalPowerRating = Literal[
    "well_powered",
    "moderate",
    "underpowered_pilot",
    "not_reported",
]

OutcomeClassification = Literal[
    "hard_clinical_outcome",
    "validated_surrogate",
    "unvalidated_biomarker",
    "unclear",
]

ReplicationStatus = Literal[
    "replicated_consensus",
    "mixed_or_conflicting",
    "single_unreplicated",
    "failed_to_replicate",
    "no_evidence",
]

ClaimVerdict = Literal[
    "strongly_supported",
    "promising_early",
    "overstated",
    "weak_unsubstantiated",
    "contradicted",
]


class EvidenceLadderCategory(BaseModel):
    tier: EvidenceLadderTier
    score: int = Field(ge=0, le=100)
    summary: str


class CausalityCategory(BaseModel):
    status: CausalityStatus
    overstated_by_video: bool
    confounder_risk: Literal["low", "moderate", "high", "unknown"]
    summary: str


class RiskFramingCategory(BaseModel):
    framing_type: RiskFramingType
    relative_metric: str | None = None
    absolute_metric: str | None = None
    nnt: str | None = None
    summary: str


class StatisticalPowerCategory(BaseModel):
    rating: StatisticalPowerRating
    sample_size_n: int | None = None
    duration: str | None = None
    summary: str


class OutcomeTypeCategory(BaseModel):
    classification: OutcomeClassification
    measured_endpoint: str
    summary: str


class ReplicationCategory(BaseModel):
    status: ReplicationStatus
    citation_context: str
    summary: str


class RawDataTransparencyCategory(BaseModel):
    video_cites_specific_study: bool
    video_shows_data: bool
    study_open_access: bool
    summary: str


class Rubric7Categories(BaseModel):
    evidence_ladder: EvidenceLadderCategory
    causality: CausalityCategory
    risk_framing: RiskFramingCategory
    statistical_power: StatisticalPowerCategory
    outcome_type: OutcomeTypeCategory
    replication: ReplicationCategory
    raw_data_transparency: RawDataTransparencyCategory


# ---------------------------------------------------------------------------
# API Request & Response Schemas
# ---------------------------------------------------------------------------


class SubmitVideoRequest(BaseModel):
    url: str = Field(..., min_length=5, description="YouTube or supported video URL")


class SubmitVideoResponse(BaseModel):
    video_id: str
    job_id: str
    status: str


class StudyResponse(BaseModel):
    id: str
    pmid: str | None = None
    doi: str | None = None
    nct_id: str | None = None
    title: str
    authors: str
    year: int | None = None
    journal: str
    study_type: str
    sample_size: int | None = None
    citation_count: int | None = None
    url: str
    is_open_access: bool
    source: str
    relationship_type: str = "supports"


class ClaimResponse(BaseModel):
    id: str
    start_sec: int
    end_sec: int
    claim_text: str
    exact_quote: str
    intervention: str
    outcome: str
    cited_study_hint: str
    verdict: str
    evidence_score: float
    creator_accuracy_score: float
    overall_explanation: str
    rubric_7_categories: Rubric7Categories | dict
    studies: list[StudyResponse] = Field(default_factory=list)


class JobResponse(BaseModel):
    id: str
    video_id: str
    status: str
    current_stage: str
    progress_pct: int
    error_message: str | None = None
    updated_at: datetime


class VideoSummaryResponse(BaseModel):
    id: str
    url: str
    platform: str
    external_id: str
    title: str
    channel: str
    thumbnail_url: str
    duration_sec: int
    transcript_source: str
    status: str
    overall_score: float | None = None
    summary_flags: list[str] = Field(default_factory=list)
    claim_counts: dict[str, int] = Field(default_factory=dict)
    total_claims: int = 0
    latest_job_id: str | None = None
    created_at: datetime


class VideoDetailResponse(VideoSummaryResponse):
    claims: list[ClaimResponse] = Field(default_factory=list)
    latest_job: JobResponse | None = None


class HealthResponse(BaseModel):
    status: str
    gemini_configured: bool
    gemini_model: str
    rust_transcriber_available: bool
    database_url_kind: str

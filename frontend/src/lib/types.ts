export interface EvidenceLadderCategory {
  tier:
    | "meta_analysis"
    | "human_rct"
    | "observational_cohort"
    | "case_control_cross_sectional"
    | "animal_in_vivo"
    | "in_vitro_cell"
    | "anecdote_or_none";
  score: number;
  summary: string;
}

export interface CausalityCategory {
  status:
    | "proven_causal"
    | "strong_observational"
    | "correlation_only"
    | "mechanistic_speculation"
    | "no_evidence";
  overstated_by_video: boolean;
  confounder_risk: "low" | "moderate" | "high" | "unknown";
  summary: string;
}

export interface RiskFramingCategory {
  framing_type:
    | "absolute_shown"
    | "relative_only_misleading"
    | "not_applicable_continuous"
    | "not_reported";
  relative_metric: string | null;
  absolute_metric: string | null;
  nnt: string | null;
  summary: string;
}

export interface StatisticalPowerCategory {
  rating: "well_powered" | "moderate" | "underpowered_pilot" | "not_reported";
  sample_size_n: number | null;
  duration: string | null;
  summary: string;
}

export interface OutcomeTypeCategory {
  classification:
    | "hard_clinical_outcome"
    | "validated_surrogate"
    | "unvalidated_biomarker"
    | "unclear";
  measured_endpoint: string;
  summary: string;
}

export interface ReplicationCategory {
  status:
    | "replicated_consensus"
    | "mixed_or_conflicting"
    | "single_unreplicated"
    | "failed_to_replicate"
    | "no_evidence";
  citation_context: string;
  summary: string;
}

export interface RawDataTransparencyCategory {
  video_cites_specific_study: boolean;
  video_shows_data: boolean;
  study_open_access: boolean;
  summary: string;
}

export interface Rubric7Categories {
  evidence_ladder: EvidenceLadderCategory;
  causality: CausalityCategory;
  risk_framing: RiskFramingCategory;
  statistical_power: StatisticalPowerCategory;
  outcome_type: OutcomeTypeCategory;
  replication: ReplicationCategory;
  raw_data_transparency: RawDataTransparencyCategory;
}

export interface StudyItem {
  id: string;
  pmid: string | null;
  doi: string | null;
  nct_id: string | null;
  title: string;
  authors: string;
  year: number | null;
  journal: string;
  study_type: string;
  sample_size: number | null;
  citation_count: number | null;
  url: string;
  is_open_access: boolean;
  source: string;
  relationship_type: string;
}

export interface ClaimItem {
  id: string;
  start_sec: number;
  end_sec: number;
  claim_text: string;
  exact_quote: string;
  intervention: string;
  outcome: string;
  cited_study_hint: string;
  verdict: string;
  evidence_score: number;
  creator_accuracy_score: number;
  overall_explanation: string;
  rubric_7_categories: Rubric7Categories;
  studies: StudyItem[];
}

export interface JobStatus {
  id: string;
  video_id: string;
  status: string;
  current_stage: string;
  progress_pct: number;
  error_message: string | null;
  updated_at: string;
}

export interface VideoSummary {
  id: string;
  url: string;
  platform: string;
  external_id: string;
  title: string;
  channel: string;
  thumbnail_url: string;
  duration_sec: number;
  transcript_source: string;
  status: string;
  overall_score: number | null;
  summary_flags: string[];
  claim_counts: Record<string, number>;
  total_claims: number;
  latest_job_id: string | null;
  created_at: string;
}

export interface VideoDetail extends VideoSummary {
  claims: ClaimItem[];
  latest_job: JobStatus | null;
}

export interface JobEvent {
  job_id: string;
  video_id: string;
  status: string;
  stage: string;
  progress_pct: number;
  error_message: string | null;
}

export interface HealthInfo {
  status: string;
  gemini_configured: boolean;
  gemini_model: string;
  rust_transcriber_available: boolean;
  database_url_kind: string;
}

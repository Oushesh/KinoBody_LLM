from pydantic import BaseModel, Field

from app.config import get_settings
from app.models.schemas import ClaimVerdict, Rubric7Categories
from app.services.literature.base import CandidateStudy
from app.services.llm.client import GeminiClient
from app.services.llm.extractor import ExtractedClaim


class GradedStudyLink(BaseModel):
    study_temp_id: str = Field(description="Must match one of the provided S1..Sn IDs")
    relationship_type: str = Field(
        description="One of: supports, contradicts, cited_by_video, context"
    )


class GradedClaimItem(BaseModel):
    claim_index: int = Field(description="0-based index of the claim in this batch")
    verdict: ClaimVerdict
    evidence_score: int = Field(ge=0, le=100, description="Strength of scientific evidence (0-100)")
    creator_accuracy_score: int = Field(
        ge=0, le=100, description="How accurately the video represented the science (0-100)"
    )
    overall_explanation: str = Field(description="2-3 sentence plain-English synthesis")
    rubric_7_categories: Rubric7Categories
    used_studies: list[GradedStudyLink] = Field(default_factory=list)


class BatchGradeOutput(BaseModel):
    graded_claims: list[GradedClaimItem]


GRADER_SYSTEM_PROMPT = """You are an evidence-based longevity medicine reviewer.
Evaluate each video claim strictly against the provided peer-reviewed studies (S1..Sn) across ALL 7 categories:
1. Evidence Ladder (meta_analysis > human_rct > observational_cohort > case_control_cross_sectional > animal_in_vivo > in_vitro_cell > anecdote_or_none)
2. Linked or Proven to Cause? (correlation vs causation, confounders, whether video overstates causality)
3. Relative or Absolute Risk? (flags relative-risk hype when absolute risk / NNT is omitted)
4. Big Enough to Find Anything? (sample size n, follow-up duration, statistical power)
5. Marker or Real Outcome? (hard clinical outcome like mortality/disease vs validated surrogate vs unvalidated biomarker)
6. Repeated by Others? (replication consensus, citation context, conflicting trials)
7. Raw Data Shown? (whether video cited a specific study / showed numbers, and whether the study is open access)

STRICT INTEGRITY RULES:
- NEVER invent study IDs, PMIDs, DOIs, or sample sizes not present in the provided studies.
- In `used_studies`, ONLY reference `study_temp_id` values actually provided for that claim (e.g. "S1", "S2").
- If no relevant studies were provided for a claim, set tier to "anecdote_or_none", verdict to "weak_unsubstantiated", and explicitly note the lack of retrieved evidence.
- Separate `evidence_score` (how strong the underlying science is) from `creator_accuracy_score` (whether the speaker accurately framed the science without hype).
"""


class ClaimGrader:
    """Grades claims in batches to minimize Gemini Free Tier API calls (~1-3 calls per video)."""

    def __init__(self, gemini: GeminiClient) -> None:
        self._gemini = gemini

    async def grade_all(
        self,
        claims_with_studies: list[tuple[ExtractedClaim, list[CandidateStudy]]],
    ) -> list[GradedClaimItem]:
        settings = get_settings()
        batch_size = max(1, settings.grading_batch_size)
        all_results: list[GradedClaimItem] = []

        for offset in range(0, len(claims_with_studies), batch_size):
            batch = claims_with_studies[offset : offset + batch_size]
            batch_output = await self._grade_batch(batch)
            # Map back in order
            by_idx = {item.claim_index: item for item in batch_output.graded_claims}
            for local_idx in range(len(batch)):
                if local_idx in by_idx:
                    all_results.append(by_idx[local_idx])
        return all_results

    async def _grade_batch(
        self,
        batch: list[tuple[ExtractedClaim, list[CandidateStudy]]],
    ) -> BatchGradeOutput:
        blocks: list[str] = []
        for idx, (claim, studies) in enumerate(batch):
            study_lines: list[str] = []
            for st in studies:
                study_lines.append(
                    f"  - [{st.temp_id}] ({st.year or 'n/a'}) {st.title}\n"
                    f"    Journal: {st.journal} | Type: {st.study_type} | Citations: {st.citation_count} | OpenAccess: {st.is_open_access}\n"
                    f"    Abstract: {st.abstract[:900] if st.abstract else 'No abstract available.'}"
                )
            studies_text = "\n".join(study_lines) if study_lines else "  (No matching studies retrieved)"
            blocks.append(
                f"=== CLAIM {idx} ===\n"
                f"Claim: {claim.claim_text}\n"
                f"Exact Video Quote: \"{claim.exact_quote}\"\n"
                f"Intervention: {claim.intervention} | Outcome: {claim.outcome}\n"
                f"Speaker Cited Hint: {claim.cited_study_hint or 'None'}\n"
                f"Retrieved Studies:\n{studies_text}"
            )

        prompt = (
            "Evaluate the following claims across all 7 scientific categories. "
            "Return one graded_claims entry per claim_index.\n\n" + "\n\n".join(blocks)
        )
        return await self._gemini.generate_structured(
            system_instruction=GRADER_SYSTEM_PROMPT,
            prompt=prompt,
            response_schema=BatchGradeOutput,
            temperature=0.1,
        )

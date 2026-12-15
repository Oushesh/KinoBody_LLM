from pydantic import BaseModel, Field

from app.config import get_settings
from app.services.llm.client import GeminiClient
from app.services.transcription.base import TranscriptResult


class ExtractedClaim(BaseModel):
    start_sec: int = Field(ge=0, description="Start timestamp in seconds")
    end_sec: int = Field(ge=0, description="End timestamp in seconds")
    claim_text: str = Field(description="Normalized, checkable scientific health/longevity claim")
    exact_quote: str = Field(description="Short verbatim quote from transcript")
    intervention: str = Field(description="Primary intervention, supplement, behavior, or exposure")
    outcome: str = Field(description="Claimed health, biomarker, or longevity outcome")
    cited_study_hint: str = Field(
        default="", description="Any study author, year, journal, or university mentioned by speaker"
    )


class ClaimExtractionOutput(BaseModel):
    claims: list[ExtractedClaim]


SYSTEM_PROMPT = """You are a rigorous biomedical & longevity fact-checking assistant.
Given a timestamped video transcript, extract ONLY concrete, scientifically verifiable health, nutrition, exercise, supplement, or longevity claims.
Rules:
1. Skip intros, sponsorships, jokes, anecdotes without factual claims, and vague opinions.
2. Convert timestamps like [04:12] into integer seconds (e.g., 252).
3. Merge duplicate statements of the same claim into one atomic claim at its first major occurrence.
4. Keep claims concise, specific, and searchable in PubMed/OpenAlex.
5. Extract at most the top {max_claims} highest-impact claims.
"""


class ClaimExtractor:
    def __init__(self, gemini: GeminiClient) -> None:
        self._gemini = gemini

    async def extract(self, title: str, transcript: TranscriptResult) -> list[ExtractedClaim]:
        settings = get_settings()
        timestamped = transcript.to_timestamped_text()
        # Keep prompt comfortably bounded for free-tier token limits (~35k chars ≈ 8-10k tokens)
        if len(timestamped) > 45_000:
            timestamped = timestamped[:45_000] + "\n...[transcript truncated for MVP limit]"

        prompt = (
            f"Video Title: {title}\n\n"
            f"Timestamped Transcript:\n{timestamped}\n\n"
            f"Extract the verifiable longevity/health claims as JSON."
        )
        result = await self._gemini.generate_structured(
            system_instruction=SYSTEM_PROMPT.format(max_claims=settings.max_claims_per_video),
            prompt=prompt,
            response_schema=ClaimExtractionOutput,
            temperature=0.1,
        )
        return result.claims[: settings.max_claims_per_video]

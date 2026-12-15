import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import AsyncSessionLocal
from app.models.orm import Claim, ClaimStudy, Job, Study, Video
from app.services.literature.base import CandidateStudy
from app.services.literature.service import LiteratureService
from app.services.llm.client import GeminiClient
from app.services.llm.extractor import ClaimExtractor
from app.services.llm.grader import ClaimGrader, GradedClaimItem
from app.services.metadata import fetch_video_metadata
from app.services.transcription.service import TranscriptionService

logger = logging.getLogger(__name__)


class JobEventBus:
    """In-memory pub/sub for streaming real-time SSE job updates to connected clients."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[asyncio.Queue[dict]]] = defaultdict(list)

    def subscribe(self, job_id: str) -> asyncio.Queue[dict]:
        queue: asyncio.Queue[dict] = asyncio.Queue()
        self._subscribers[job_id].append(queue)
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue[dict]) -> None:
        if job_id in self._subscribers and queue in self._subscribers[job_id]:
            self._subscribers[job_id].remove(queue)
            if not self._subscribers[job_id]:
                del self._subscribers[job_id]

    async def publish(self, job_id: str, payload: dict) -> None:
        for queue in list(self._subscribers.get(job_id, [])):
            await queue.put(payload)


event_bus = JobEventBus()


async def stream_job_events(job_id: str) -> AsyncIterator[str]:
    queue = event_bus.subscribe(job_id)
    try:
        # Send current DB snapshot immediately on connect
        async with AsyncSessionLocal() as db:
            job = await db.get(Job, job_id)
            if job:
                snapshot = {
                    "job_id": job.id,
                    "video_id": job.video_id,
                    "status": job.status,
                    "stage": job.current_stage,
                    "progress_pct": job.progress_pct,
                    "error_message": job.error_message,
                }
                yield f"data: {json.dumps(snapshot)}\n\n"
                if job.status in {"completed", "failed"}:
                    return

        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=20.0)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("status") in {"completed", "failed"}:
                    break
            except TimeoutError:
                yield ": heartbeat\n\n"
    finally:
        event_bus.unsubscribe(job_id, queue)


async def _update_job(
    db: AsyncSession,
    job_id: str,
    video_id: str,
    *,
    status: str,
    stage: str,
    progress_pct: int,
    error_message: str | None = None,
) -> None:
    job = await db.get(Job, job_id)
    if job:
        job.status = status
        job.current_stage = stage
        job.progress_pct = progress_pct
        job.error_message = error_message
        job.updated_at = datetime.now(UTC)
        await db.commit()

    await event_bus.publish(
        job_id,
        {
            "job_id": job_id,
            "video_id": video_id,
            "status": status,
            "stage": stage,
            "progress_pct": progress_pct,
            "error_message": error_message,
        },
    )


def _compute_summary_flags(graded_items: list[GradedClaimItem]) -> list[str]:
    flags: list[str] = []
    rel_risk_count = sum(
        1
        for g in graded_items
        if g.rubric_7_categories.risk_framing.framing_type == "relative_only_misleading"
    )
    causal_overstate = sum(
        1 for g in graded_items if g.rubric_7_categories.causality.overstated_by_video
    )
    animal_or_cell = sum(
        1
        for g in graded_items
        if g.rubric_7_categories.evidence_ladder.tier in {"animal_in_vivo", "in_vitro_cell"}
    )
    unvalidated_markers = sum(
        1
        for g in graded_items
        if g.rubric_7_categories.outcome_type.classification == "unvalidated_biomarker"
    )

    if rel_risk_count:
        flags.append(f"{rel_risk_count} claim(s) used Relative Risk without Absolute Risk")
    if causal_overstate:
        flags.append(f"{causal_overstate} claim(s) overstated correlation as causation")
    if animal_or_cell:
        flags.append(f"{animal_or_cell} claim(s) rely on animal/cell studies only")
    if unvalidated_markers:
        flags.append(f"{unvalidated_markers} claim(s) rely on unvalidated biomarkers")
    return flags


async def _get_or_create_study(db: AsyncSession, candidate: CandidateStudy) -> Study:
    existing: Study | None = None
    if candidate.pmid:
        res = await db.execute(select(Study).where(Study.pmid == candidate.pmid))
        existing = res.scalar_one_or_none()
    if existing is None and candidate.doi:
        res = await db.execute(select(Study).where(Study.doi == candidate.doi))
        existing = res.scalar_one_or_none()

    if existing is not None:
        return existing

    study = Study(
        pmid=candidate.pmid,
        doi=candidate.doi,
        nct_id=candidate.nct_id,
        title=candidate.title,
        authors=candidate.authors,
        year=candidate.year,
        journal=candidate.journal,
        study_type=candidate.study_type,
        sample_size=candidate.sample_size,
        citation_count=candidate.citation_count,
        abstract=candidate.abstract,
        url=candidate.url,
        is_open_access=candidate.is_open_access,
        source=candidate.source,
    )
    db.add(study)
    await db.flush()
    return study


async def run_video_analysis_pipeline(video_id: str, job_id: str, url: str) -> None:
    """Background task executing all 4 pipeline stages with SSE progress updates."""
    transcription_service = TranscriptionService()
    literature_service = LiteratureService()

    async with AsyncSessionLocal() as db:
        try:
            await _update_job(
                db, job_id, video_id, status="running", stage="Fetching video metadata...", progress_pct=10
            )
            meta = await fetch_video_metadata(url)

            video = await db.get(Video, video_id)
            if video is None:
                return
            video.platform = meta.platform
            video.external_id = meta.external_id
            video.title = meta.title
            video.channel = meta.channel
            video.thumbnail_url = meta.thumbnail_url
            video.duration_sec = meta.duration_sec
            video.status = "processing"
            await db.commit()

            async def _on_transcript_status(msg: str) -> None:
                await _update_job(
                    db, job_id, video_id, status="running", stage=msg, progress_pct=25
                )

            transcript = await transcription_service.get_transcript(
                url=meta.url,
                platform=meta.platform,
                external_id=meta.external_id,
                on_status=_on_transcript_status,
            )
            video.transcript_source = transcript.source
            await db.commit()

            await _update_job(
                db,
                job_id,
                video_id,
                status="running",
                stage=f"Transcript ready ({len(transcript.segments)} segments). Extracting longevity claims...",
                progress_pct=45,
            )

            gemini = GeminiClient()
            extractor = ClaimExtractor(gemini)
            extracted_claims = await extractor.extract(video.title, transcript)

            if not extracted_claims:
                video.status = "completed"
                video.overall_score = None
                video.summary_flags = ["No checkable longevity or health claims detected."]
                await db.commit()
                await _update_job(
                    db,
                    job_id,
                    video_id,
                    status="completed",
                    stage="Completed (no checkable claims found)",
                    progress_pct=100,
                )
                return

            await _update_job(
                db,
                job_id,
                video_id,
                status="running",
                stage=f"Extracted {len(extracted_claims)} claims. Searching PubMed, OpenAlex & Semantic Scholar...",
                progress_pct=60,
            )

            # Fan out literature retrieval across claims with bounded concurrency
            lit_sem = asyncio.Semaphore(3)

            async def _fetch_for_claim(claim):
                async with lit_sem:
                    return await literature_service.search_for_claim(
                        intervention=claim.intervention,
                        outcome=claim.outcome,
                        claim_text=claim.claim_text,
                        cited_study_hint=claim.cited_study_hint,
                    )

            studies_per_claim = await asyncio.gather(
                *[_fetch_for_claim(c) for c in extracted_claims]
            )
            claims_with_studies = list(zip(extracted_claims, studies_per_claim))

            await _update_job(
                db,
                job_id,
                video_id,
                status="running",
                stage=f"Grading {len(extracted_claims)} claims across 7 scientific categories...",
                progress_pct=80,
            )

            grader = ClaimGrader(gemini)
            graded_items = await grader.grade_all(claims_with_studies)

            # Persist claims & linked studies
            scores: list[float] = []
            for (raw_claim, candidates), graded in zip(claims_with_studies, graded_items):
                claim_row = Claim(
                    video_id=video_id,
                    start_sec=raw_claim.start_sec,
                    end_sec=raw_claim.end_sec,
                    claim_text=raw_claim.claim_text,
                    exact_quote=raw_claim.exact_quote,
                    intervention=raw_claim.intervention,
                    outcome=raw_claim.outcome,
                    cited_study_hint=raw_claim.cited_study_hint,
                    verdict=graded.verdict,
                    evidence_score=float(graded.evidence_score),
                    creator_accuracy_score=float(graded.creator_accuracy_score),
                    overall_explanation=graded.overall_explanation,
                    rubric_7_categories=graded.rubric_7_categories.model_dump(),
                )
                db.add(claim_row)
                await db.flush()

                # Weighted composite per claim (60% scientific evidence, 40% creator accuracy)
                scores.append(round(0.6 * graded.evidence_score + 0.4 * graded.creator_accuracy_score, 1))

                by_temp_id = {c.temp_id: c for c in candidates}
                linked_ids: set[str] = set()

                for link in graded.used_studies:
                    cand = by_temp_id.get(link.study_temp_id)
                    if not cand or link.study_temp_id in linked_ids:
                        continue
                    linked_ids.add(link.study_temp_id)
                    study_row = await _get_or_create_study(db, cand)
                    db.add(
                        ClaimStudy(
                            claim_id=claim_row.id,
                            study_id=study_row.id,
                            relationship_type=link.relationship_type,
                            relevance_score=0.9,
                        )
                    )

                # If grader returned no links but we retrieved relevant studies, attach top 2 as context
                if not linked_ids and candidates:
                    for cand in candidates[:2]:
                        study_row = await _get_or_create_study(db, cand)
                        db.add(
                            ClaimStudy(
                                claim_id=claim_row.id,
                                study_id=study_row.id,
                                relationship_type="context",
                                relevance_score=0.5,
                            )
                        )

            video.status = "completed"
            video.overall_score = round(sum(scores) / len(scores), 1) if scores else None
            video.summary_flags = _compute_summary_flags(graded_items)
            await db.commit()

            await _update_job(
                db,
                job_id,
                video_id,
                status="completed",
                stage="Analysis complete!",
                progress_pct=100,
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Pipeline failed for video_id=%s", video_id)
            video = await db.get(Video, video_id)
            if video:
                video.status = "failed"
                await db.commit()
            await _update_job(
                db,
                job_id,
                video_id,
                status="failed",
                stage="Failed",
                progress_pct=100,
                error_message=str(exc),
            )

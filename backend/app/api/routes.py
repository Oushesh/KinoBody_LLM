import asyncio
from collections import Counter

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.db import get_db
from app.errors import InvalidVideoUrlError, JobNotFoundError, VideoNotFoundError
from app.models.orm import Claim, ClaimStudy, Job, Video
from app.models.schemas import (
    ClaimResponse,
    HealthResponse,
    JobResponse,
    StudyResponse,
    SubmitVideoRequest,
    SubmitVideoResponse,
    VideoDetailResponse,
    VideoSummaryResponse,
)
from app.services.metadata import parse_youtube_id
from app.services.pipeline import run_video_analysis_pipeline, stream_job_events

router = APIRouter(prefix="/api", tags=["kinobody"])

# Keep strong references to background tasks so they are not garbage-collected
_BACKGROUND_TASKS: set[asyncio.Task] = set()


def _serialize_video_summary(video: Video) -> VideoSummaryResponse:
    counts = dict(Counter(c.verdict for c in video.claims))
    latest_job_id = video.jobs[0].id if video.jobs else None
    return VideoSummaryResponse(
        id=video.id,
        url=video.url,
        platform=video.platform,
        external_id=video.external_id,
        title=video.title,
        channel=video.channel,
        thumbnail_url=video.thumbnail_url,
        duration_sec=video.duration_sec,
        transcript_source=video.transcript_source,
        status=video.status,
        overall_score=video.overall_score,
        summary_flags=video.summary_flags or [],
        claim_counts=counts,
        total_claims=len(video.claims),
        latest_job_id=latest_job_id,
        created_at=video.created_at,
    )


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    gemini_ok = bool(
        settings.gemini_api_key and settings.gemini_api_key != "your_gemini_api_key_here"
    )
    return HealthResponse(
        status="ok",
        gemini_configured=gemini_ok,
        gemini_model=settings.gemini_model,
        rust_transcriber_available=settings.resolved_rust_bin.exists(),
        database_url_kind="sqlite" if "sqlite" in settings.database_url else "postgres",
    )


@router.post("/videos", response_model=SubmitVideoResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_video(
    payload: SubmitVideoRequest, db: AsyncSession = Depends(get_db)
) -> SubmitVideoResponse:
    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        raise InvalidVideoUrlError("Video URL must start with http:// or https://")

    yt_id = parse_youtube_id(url)
    video = Video(
        url=url,
        platform="youtube" if yt_id else "other",
        external_id=yt_id or "",
        title=f"Analyzing video..." if not yt_id else f"YouTube Video ({yt_id})",
        thumbnail_url=f"https://img.youtube.com/vi/{yt_id}/hqdefault.jpg" if yt_id else "",
        status="queued",
    )
    db.add(video)
    await db.flush()

    job = Job(video_id=video.id, status="queued", current_stage="Queued", progress_pct=0)
    db.add(job)
    await db.commit()

    task = asyncio.create_task(run_video_analysis_pipeline(video.id, job.id, url))
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)

    return SubmitVideoResponse(video_id=video.id, job_id=job.id, status="queued")


@router.get("/videos", response_model=list[VideoSummaryResponse])
async def list_videos(
    search: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[VideoSummaryResponse]:
    stmt = (
        select(Video)
        .options(selectinload(Video.claims), selectinload(Video.jobs))
        .order_by(Video.created_at.desc())
    )
    result = await db.execute(stmt)
    videos = list(result.scalars().all())
    if search:
        q = search.lower().strip()
        videos = [v for v in videos if q in v.title.lower() or q in v.channel.lower()]
    return [_serialize_video_summary(v) for v in videos]


@router.get("/videos/{video_id}", response_model=VideoDetailResponse)
async def get_video(video_id: str, db: AsyncSession = Depends(get_db)) -> VideoDetailResponse:
    stmt = (
        select(Video)
        .where(Video.id == video_id)
        .options(
            selectinload(Video.jobs),
            selectinload(Video.claims)
            .selectinload(Claim.study_links)
            .selectinload(ClaimStudy.study),
        )
    )
    result = await db.execute(stmt)
    video = result.scalar_one_or_none()
    if video is None:
        raise VideoNotFoundError(f"Video {video_id} not found")

    summary = _serialize_video_summary(video)
    claims_resp: list[ClaimResponse] = []
    for c in video.claims:
        studies = [
            StudyResponse(
                id=link.study.id,
                pmid=link.study.pmid,
                doi=link.study.doi,
                nct_id=link.study.nct_id,
                title=link.study.title,
                authors=link.study.authors,
                year=link.study.year,
                journal=link.study.journal,
                study_type=link.study.study_type,
                sample_size=link.study.sample_size,
                citation_count=link.study.citation_count,
                url=link.study.url,
                is_open_access=link.study.is_open_access,
                source=link.study.source,
                relationship_type=link.relationship_type,
            )
            for link in c.study_links
            if link.study is not None
        ]
        claims_resp.append(
            ClaimResponse(
                id=c.id,
                start_sec=c.start_sec,
                end_sec=c.end_sec,
                claim_text=c.claim_text,
                exact_quote=c.exact_quote,
                intervention=c.intervention,
                outcome=c.outcome,
                cited_study_hint=c.cited_study_hint,
                verdict=c.verdict,
                evidence_score=c.evidence_score,
                creator_accuracy_score=c.creator_accuracy_score,
                overall_explanation=c.overall_explanation,
                rubric_7_categories=c.rubric_7_categories,
                studies=studies,
            )
        )

    latest_job = None
    if video.jobs:
        j = video.jobs[0]
        latest_job = JobResponse(
            id=j.id,
            video_id=j.video_id,
            status=j.status,
            current_stage=j.current_stage,
            progress_pct=j.progress_pct,
            error_message=j.error_message,
            updated_at=j.updated_at,
        )

    return VideoDetailResponse(
        **summary.model_dump(),
        claims=claims_resp,
        latest_job=latest_job,
    )


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(video_id: str, db: AsyncSession = Depends(get_db)) -> None:
    video = await db.get(Video, video_id)
    if video is None:
        raise VideoNotFoundError(f"Video {video_id} not found")
    await db.delete(video)
    await db.commit()


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, db: AsyncSession = Depends(get_db)) -> StreamingResponse:
    job = await db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found")
    return StreamingResponse(
        stream_job_events(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

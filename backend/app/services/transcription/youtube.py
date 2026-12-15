import asyncio

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

from app.errors import CaptionsUnavailableError
from app.services.transcription.base import (
    TranscriberProvider,
    TranscriptResult,
    TranscriptSegment,
)


class YouTubeTranscriptProvider(TranscriberProvider):
    """Primary zero-RAM transcript provider using youtube-transcript-api."""

    name = "youtube_captions"

    async def transcribe(self, url: str, external_id: str) -> TranscriptResult:
        if not external_id:
            raise CaptionsUnavailableError("No YouTube video ID available for captions lookup.")

        def _fetch() -> list[TranscriptSegment]:
            api = YouTubeTranscriptApi()
            try:
                fetched = api.fetch(external_id, languages=["en", "en-US", "en-GB"])
            except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable) as exc:
                raise CaptionsUnavailableError(f"YouTube captions unavailable: {exc}") from exc
            except Exception as exc:  # noqa: BLE001
                raise CaptionsUnavailableError(f"Failed fetching YouTube captions: {exc}") from exc

            segments: list[TranscriptSegment] = []
            for item in fetched:
                text = getattr(item, "text", None) or (item.get("text") if isinstance(item, dict) else "")
                start = float(getattr(item, "start", 0.0) if not isinstance(item, dict) else item.get("start", 0.0))
                duration = float(
                    getattr(item, "duration", 0.0) if not isinstance(item, dict) else item.get("duration", 0.0)
                )
                cleaned = " ".join(str(text).split())
                if cleaned:
                    segments.append(
                        TranscriptSegment(start_sec=start, end_sec=start + duration, text=cleaned)
                    )
            if not segments:
                raise CaptionsUnavailableError("YouTube returned an empty transcript.")
            return segments

        segments = await asyncio.to_thread(_fetch)
        return TranscriptResult(source=self.name, segments=segments)

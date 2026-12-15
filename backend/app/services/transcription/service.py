from collections.abc import Awaitable, Callable

from app.errors import CaptionsUnavailableError, TranscriptionError
from app.services.transcription.base import TranscriptResult
from app.services.transcription.candle_rust import CandleRustProvider
from app.services.transcription.youtube import YouTubeTranscriptProvider

ProgressCallback = Callable[[str], Awaitable[None]]


class TranscriptionService:
    """Orchestrates primary (YouTube captions) -> fallback (Rust candle Whisper)."""

    def __init__(self) -> None:
        self.youtube = YouTubeTranscriptProvider()
        self.rust_candle = CandleRustProvider()

    async def get_transcript(
        self,
        url: str,
        platform: str,
        external_id: str,
        on_status: ProgressCallback | None = None,
    ) -> TranscriptResult:
        if platform == "youtube" and external_id:
            try:
                if on_status:
                    await on_status("Fetching YouTube captions (0 MB local RAM)...")
                return await self.youtube.transcribe(url, external_id)
            except CaptionsUnavailableError as exc:
                if on_status:
                    await on_status(
                        f"Captions unavailable ({exc.message[:80]}). Falling back to Rust candle Whisper..."
                    )

        try:
            return await self.rust_candle.transcribe(url, external_id)
        except Exception as exc:  # noqa: BLE001
            raise TranscriptionError(f"All transcription providers failed: {exc}") from exc

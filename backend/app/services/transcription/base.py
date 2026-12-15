from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TranscriptSegment:
    start_sec: float
    end_sec: float
    text: str


@dataclass(frozen=True)
class TranscriptResult:
    source: str
    segments: list[TranscriptSegment]

    def to_timestamped_text(self) -> str:
        lines: list[str] = []
        for seg in self.segments:
            mins, secs = divmod(int(seg.start_sec), 60)
            lines.append(f"[{mins:02d}:{secs:02d}] {seg.text.strip()}")
        return "\n".join(lines)


class TranscriberProvider(ABC):
    name: str

    @abstractmethod
    async def transcribe(self, url: str, external_id: str) -> TranscriptResult:
        """Return timestamped transcript segments or raise a typed AppError."""

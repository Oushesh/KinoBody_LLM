import asyncio
import json
import tempfile
from pathlib import Path

from app.config import get_settings
from app.errors import RustTranscriberError
from app.services.transcription.base import (
    TranscriberProvider,
    TranscriptResult,
    TranscriptSegment,
)


class CandleRustProvider(TranscriberProvider):
    """Fallback local transcriber: downloads 16kHz mono WAV via yt-dlp + invokes pure-Rust candle CLI."""

    name = "rust_candle_whisper"

    async def transcribe(self, url: str, external_id: str) -> TranscriptResult:
        settings = get_settings()
        rust_bin = settings.resolved_rust_bin
        if not rust_bin.exists():
            raise RustTranscriberError(
                f"Rust candle transcriber binary not found at {rust_bin}. "
                "Build it with: cd transcriber && cargo build --release --features metal"
            )

        with tempfile.TemporaryDirectory(prefix="kinobody_audio_") as tmp_dir:
            wav_path = Path(tmp_dir) / "audio.wav"
            await self._download_wav(url, wav_path)
            return await self._run_rust_cli(rust_bin, wav_path, settings.rust_whisper_model)

    async def _download_wav(self, url: str, wav_path: Path) -> None:
        cmd = [
            "yt-dlp",
            "-x",
            "--audio-format",
            "wav",
            "--postprocessor-args",
            "ffmpeg:-ar 16000 -ac 1",
            "-o",
            str(wav_path.with_suffix(".%(ext)s")),
            url,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0 or not wav_path.exists():
            raise RustTranscriberError(
                f"yt-dlp audio extraction failed (code={proc.returncode}): {stderr.decode(errors='ignore')[:400]}"
            )

    async def _run_rust_cli(
        self, rust_bin: Path, wav_path: Path, model_id: str
    ) -> TranscriptResult:
        cmd = [str(rust_bin), "--input", str(wav_path), "--model", model_id]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            raw_err = stderr.decode(errors="ignore").strip()
            try:
                err_obj = json.loads(raw_err.splitlines()[-1])
                msg = f"[{err_obj.get('error_code', 'RUST_ERROR')}] {err_obj.get('message', raw_err)}"
            except Exception:  # noqa: BLE001
                msg = raw_err[:500] or f"Rust transcriber exited with code {proc.returncode}"
            raise RustTranscriberError(msg)

        try:
            payload = json.loads(stdout.decode("utf-8"))
            segments = [
                TranscriptSegment(
                    start_sec=float(s["start_sec"]),
                    end_sec=float(s["end_sec"]),
                    text=str(s["text"]).strip(),
                )
                for s in payload.get("segments", [])
                if str(s.get("text", "")).strip()
            ]
        except Exception as exc:  # noqa: BLE001
            raise RustTranscriberError(f"Failed parsing Rust transcriber JSON: {exc}") from exc

        if not segments:
            raise RustTranscriberError("Rust transcriber returned zero segments.")
        return TranscriptResult(source=self.name, segments=segments)

import asyncio
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.errors import LLMConfigError, LLMRateLimitError

T = TypeVar("T", bound=BaseModel)


class GeminiClient:
    """Thin rate-limited wrapper around Google GenAI SDK with strict Pydantic structured outputs."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
            raise LLMConfigError(
                "GEMINI_API_KEY is not configured. Get a free key at https://aistudio.google.com "
                "and set GEMINI_API_KEY in backend/.env"
            )
        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._model = settings.gemini_model
        self._sem = asyncio.Semaphore(settings.gemini_max_concurrency)

    async def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[T],
        temperature: float = 0.1,
    ) -> T:
        async with self._sem:
            return await self._call_with_retry(
                system_instruction=system_instruction,
                prompt=prompt,
                response_schema=response_schema,
                temperature=temperature,
            )

    @retry(
        retry=retry_if_exception_type(LLMRateLimitError),
        wait=wait_exponential(multiplier=2, min=4, max=45),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    async def _call_with_retry(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[T],
        temperature: float,
    ) -> T:
        def _invoke() -> T:
            try:
                response = self._client.models.generate_content(
                    model=self._model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=temperature,
                        response_mime_type="application/json",
                        response_schema=response_schema,
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "503" in msg:
                    raise LLMRateLimitError(f"Gemini transient/rate-limit error: {msg[:240]}") from exc
                raise

            if response.parsed is not None:
                return response.parsed  # type: ignore[return-value]
            return response_schema.model_validate_json(response.text or "{}")

        return await asyncio.to_thread(_invoke)

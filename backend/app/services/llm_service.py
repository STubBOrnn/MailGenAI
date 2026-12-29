"""The only file that talks to Groq.

Keeping all Groq code here means the rest of the app does not care which
LLM provider we use. Tests replace this class with a fake one.
"""
import logging
import time
from dataclasses import dataclass

import groq
from groq import Groq

logger = logging.getLogger("mailgenai.llm")


class LLMServiceError(Exception):
    """A Groq problem translated into an HTTP status our API can return."""

    def __init__(self, status_code: int, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.retry_after = retry_after


@dataclass
class LLMResult:
    content: str
    model: str
    finish_reason: str | None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int


class LLMService:
    def __init__(self, client: Groq, model: str, temperature: float, max_completion_tokens: int):
        self.client = client
        self.model = model
        self.temperature = temperature
        self.max_completion_tokens = max_completion_tokens

    def generate(self, system_prompt: str, user_prompt: str, end_user_id: str | None = None) -> LLMResult:
        """Send one chat completion request and return the text plus token usage."""
        started = time.perf_counter()
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=self.temperature,
                max_completion_tokens=self.max_completion_tokens,
                user=end_user_id,  # lets Groq attribute abuse reports; never send emails here
            )
        # Order matters: the specific exceptions are subclasses of the general ones.
        except groq.RateLimitError as exc:
            retry_after = _retry_after_seconds(exc)
            logger.warning("Groq rate limit hit; retry after %s s", retry_after)
            raise LLMServiceError(
                503, "The AI provider is busy (rate limit reached). Please try again shortly.", retry_after
            ) from exc
        except groq.AuthenticationError as exc:
            logger.error("Groq rejected the API key (401). Check GROQ_API_KEY.")
            raise LLMServiceError(500, "The AI service is not configured correctly.") from exc
        except groq.BadRequestError as exc:
            logger.error("Groq rejected the request (400): %s", exc.message)
            raise LLMServiceError(502, "The AI provider rejected the request.") from exc
        except groq.APITimeoutError as exc:
            logger.warning("Groq request timed out")
            raise LLMServiceError(504, "The AI provider took too long to respond. Please retry.") from exc
        except groq.APIConnectionError as exc:
            logger.warning("Could not reach Groq: %s", exc)
            raise LLMServiceError(503, "Could not reach the AI provider. Please retry.") from exc
        except groq.APIStatusError as exc:
            logger.error("Groq returned HTTP %s", exc.status_code)
            raise LLMServiceError(502, "The AI provider returned an error. Please retry.") from exc

        latency_ms = int((time.perf_counter() - started) * 1000)

        if not completion.choices:
            raise LLMServiceError(502, "The AI provider returned no choices.")
        choice = completion.choices[0]
        content = (choice.message.content or "").strip()
        if not content:
            raise LLMServiceError(502, "The AI provider returned an empty message. Please retry.")

        usage = completion.usage
        result = LLMResult(
            content=content,
            model=completion.model,
            finish_reason=choice.finish_reason,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
            total_tokens=usage.total_tokens if usage else 0,
            latency_ms=latency_ms,
        )
        logger.info(
            "Groq ok model=%s tokens=%s latency_ms=%s", result.model, result.total_tokens, latency_ms
        )
        return result


def _retry_after_seconds(exc: groq.APIStatusError) -> int | None:
    """Read Groq's retry-after header (seconds) if it is present and numeric."""
    value = exc.response.headers.get("retry-after") if exc.response is not None else None
    try:
        return max(1, int(float(value))) if value is not None else None
    except ValueError:
        return None

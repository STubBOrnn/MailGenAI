"""LLMService with a fake Groq client: success path and error translation."""
from types import SimpleNamespace

import groq
import httpx
import pytest

from app.services.llm_service import LLMService, LLMServiceError

URL = "https://api.groq.com/openai/v1/chat/completions"


def _completion(text="Hello Priya", finish_reason="stop"):
    return SimpleNamespace(
        model="llama-3.3-70b-versatile",
        choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish_reason)],
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20, total_tokens=120),
    )


class FakeGroqClient:
    def __init__(self, result=None, error=None):
        self.kwargs = None
        create = self._create
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))
        self._result, self._error = result, error

    def _create(self, **kwargs):
        self.kwargs = kwargs
        if self._error:
            raise self._error
        return self._result


def _status_error(cls, code, headers=None):
    response = httpx.Response(code, headers=headers or {}, request=httpx.Request("POST", URL))
    return cls("error", response=response, body=None)


def _service(client):
    return LLMService(client, "llama-3.3-70b-versatile", 0.7, 600)


def test_success_returns_text_and_usage():
    client = FakeGroqClient(result=_completion())
    result = _service(client).generate("system", "user", end_user_id="u1")
    assert result.content == "Hello Priya" and result.total_tokens == 120
    assert client.kwargs["messages"][0] == {"role": "system", "content": "system"}
    assert client.kwargs["max_completion_tokens"] == 600


@pytest.mark.parametrize("error, expected_status", [
    (_status_error(groq.RateLimitError, 429, {"retry-after": "12"}), 503),
    (_status_error(groq.AuthenticationError, 401), 500),
    (_status_error(groq.BadRequestError, 400), 502),
    (_status_error(groq.InternalServerError, 500), 502),
    (groq.APITimeoutError(request=httpx.Request("POST", URL)), 504),
    (groq.APIConnectionError(request=httpx.Request("POST", URL)), 503),
])
def test_errors_are_translated(error, expected_status):
    with pytest.raises(LLMServiceError) as info:
        _service(FakeGroqClient(error=error)).generate("s", "u")
    assert info.value.status_code == expected_status
    if expected_status == 503 and isinstance(error, groq.RateLimitError):
        assert info.value.retry_after == 12


def test_empty_answer_is_an_error():
    with pytest.raises(LLMServiceError) as info:
        _service(FakeGroqClient(result=_completion(text="   "))).generate("s", "u")
    assert info.value.status_code == 502

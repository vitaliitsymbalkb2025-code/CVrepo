import httpx
import openai
import pytest

from confectionery_agent.llm import LLM, LLMError


def _rate_limit():
    req = httpx.Request("POST", "http://x")
    return openai.RateLimitError("429", response=httpx.Response(429, request=req, headers={"retry-after": "1"}), body=None)


class Flaky:
    def __init__(self, fails, exc):
        self.fails, self.exc, self.n = fails, exc, 0
        self.chat = self
        self.completions = self

    def create(self, **kw):
        self.n += 1
        if self.n <= self.fails:
            raise self.exc
        return type("R", (), {"choices": [type("C", (), {"message": "OK"})()]})()


def test_retries_429_with_backoff_then_succeeds():
    sleeps = []
    client = Flaky(2, _rate_limit())
    llm = LLM("", "k", "m", client=client, sleep=sleeps.append)
    assert llm.chat([], []) == "OK"
    assert client.n == 3 and len(sleeps) == 2


def test_gives_friendly_error_after_retries():
    llm = LLM("", "k", "m", client=Flaky(99, _rate_limit()), sleep=lambda s: None, max_retries=2)
    with pytest.raises(LLMError, match="429"):
        llm.chat([], [])


def test_missing_key_is_explained():
    with pytest.raises(LLMError, match="LLM_API_KEY"):
        LLM("http://x", "", "m").chat([], [])

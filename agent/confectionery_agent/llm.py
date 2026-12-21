"""LLM client: any OpenAI-compatible endpoint. Handles 429 with exponential backoff."""
import random
import time
from typing import Any, Callable

import openai


class LLMError(Exception):
    """Carries a user-facing (Ukrainian) message."""


class LLM:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        *,
        client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        max_retries: int = 4,
    ) -> None:
        # max_retries=0: we do our own retries so the user sees a clear message
        self._client = client or openai.OpenAI(base_url=base_url, api_key=api_key or "missing", max_retries=0, timeout=60)
        self.model = model
        self._sleep = sleep
        self._max_retries = max_retries
        self._has_key = bool(api_key) or client is not None

    def chat(self, messages: list[dict], tools: list[dict]) -> Any:
        """Returns the first choice message. Raises LLMError with a friendly text."""
        if not self._has_key:
            raise LLMError("Не задано LLM_API_KEY у .env. Отримайте ключ і додайте його (див. README).")
        delay = 2.0
        for attempt in range(self._max_retries + 1):
            try:
                resp = self._client.chat.completions.create(
                    model=self.model, messages=messages, tools=tools, tool_choice="auto", temperature=0.2
                )
                return resp.choices[0].message
            except openai.RateLimitError as e:
                if attempt == self._max_retries:
                    raise LLMError("Перевищено ліміт запитів до LLM (429). Зачекайте хвилину і повторіть.") from e
                self._sleep(self._retry_after(e, delay) + random.uniform(0, 0.5))
                delay *= 2
            except (openai.AuthenticationError, openai.PermissionDeniedError) as e:
                raise LLMError("LLM відхилив ключ (401/403). Перевірте LLM_API_KEY.") from e
            except openai.NotFoundError as e:
                raise LLMError(f"Модель '{self.model}' не знайдена. Змініть LLM_MODEL (команда `models` покаже доступні).") from e
            except (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError) as e:
                if attempt == self._max_retries:
                    raise LLMError("LLM-провайдер недоступний. Спробуйте пізніше.") from e
                self._sleep(delay)
                delay *= 2
            except openai.BadRequestError as e:
                raise LLMError(f"LLM відхилив запит: {getattr(e, 'message', e)}") from e
        raise LLMError("LLM не відповів")  # pragma: no cover

    @staticmethod
    def _retry_after(e: openai.RateLimitError, default: float) -> float:
        try:
            return min(float(e.response.headers["retry-after"]), 30.0)
        except (KeyError, ValueError, AttributeError, TypeError):
            return default

    def list_models(self) -> list[str]:
        return sorted(m.id for m in self._client.models.list())

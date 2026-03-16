from __future__ import annotations

from typing import Any

import httpx

from app.providers.llm.base import LLMProvider, LLMResult


class OllamaLLMProvider(LLMProvider):
    def __init__(self, base_url: str, model_name: str) -> None:
        self.provider_name = 'ollama'
        self.base_url = base_url.rstrip('/')
        self.model_name = model_name

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_output_tokens: int | None = None,
    ) -> LLMResult:
        payload: dict[str, Any] = {
            'model': self.model_name,
            'prompt': self._messages_to_prompt(messages),
            'stream': False,
            'options': {'temperature': temperature},
        }
        if max_output_tokens is not None:
            payload['options']['num_predict'] = max_output_tokens

        with httpx.Client(timeout=120.0) as client:
            response = client.post(f'{self.base_url}/api/generate', json=payload)
            if response.status_code >= 400:
                detail = response.text.strip()
                raise RuntimeError(
                    f'Ollama request failed with status {response.status_code} '
                    f'at {self.base_url}/api/generate: {detail}'
                )
            data = response.json()

        return LLMResult(text=(data.get('response') or '').strip(), raw=data)

    @staticmethod
    def _messages_to_prompt(messages: list[dict[str, str]]) -> str:
        parts: list[str] = []
        for msg in messages:
            role = (msg.get('role') or 'user').strip().lower()
            content = (msg.get('content') or '').strip()
            if not content:
                continue
            if role == 'system':
                parts.append(f'System:\n{content}')
            elif role == 'assistant':
                parts.append(f'Assistant:\n{content}')
            else:
                parts.append(f'User:\n{content}')
        parts.append('Assistant:\n')
        return '\n\n'.join(parts)

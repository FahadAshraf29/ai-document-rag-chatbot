from __future__ import annotations

import httpx

from app.providers.llm.base import LLMProvider, LLMResult


def _extract_output_text(response_json: dict) -> str:
    if isinstance(response_json.get('output_text'), str) and response_json['output_text'].strip():
        return response_json['output_text'].strip()

    output = response_json.get('output', [])
    texts: list[str] = []
    for item in output:
        if item.get('type') != 'message':
            continue
        for content_item in item.get('content', []):
            if content_item.get('type') == 'output_text':
                text = content_item.get('text', '')
                if text:
                    texts.append(text)
    return '\n'.join(texts).strip()


class OpenAILLMProvider(LLMProvider):
    def __init__(self, base_url: str, api_key: str, model_name: str) -> None:
        self.provider_name = 'openai'
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model_name = model_name

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_output_tokens: int | None = None,
    ) -> LLMResult:
        system_messages = [m['content'] for m in messages if m['role'] == 'system']
        non_system_messages = [
            {'role': m['role'], 'content': m['content']}
            for m in messages
            if m['role'] in {'user', 'assistant'}
        ]

        payload: dict = {
            'model': self.model_name,
            'input': non_system_messages,
            'temperature': temperature,
        }
        if system_messages:
            payload['instructions'] = '\n\n'.join(system_messages)
        if max_output_tokens:
            payload['max_output_tokens'] = max_output_tokens

        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }

        with httpx.Client(timeout=120.0) as client:
            response = client.post(f'{self.base_url}/responses', headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        return LLMResult(text=_extract_output_text(data), raw=data)

import time
import httpx
import logging
import asyncio
import json
from typing import List, Dict, Any, AsyncGenerator
from app.services.ai.base_provider import BaseProvider, AIResponse, AIProviderError

logger = logging.getLogger(__name__)

class OpenAIProvider(BaseProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.openai.com/v1"

    async def complete(self, messages: List[Dict[str, Any]], config: Dict[str, Any]) -> AIResponse:
        start_time = time.monotonic()
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": config.get("model", "gpt-3.5-turbo"),
            "messages": messages,
            "temperature": config.get("temperature", 0.7)
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            for attempt in range(3):
                try:
                    response = await client.post(url, headers=headers, json=payload)
                    response.raise_for_status()
                    data = response.json()
                    
                    content = data["choices"][0]["message"]["content"]
                    tokens_used = data.get("usage", {}).get("total_tokens", 0)
                    latency_ms = int((time.monotonic() - start_time) * 1000)
                    
                    return AIResponse(content=content, tokens_used=tokens_used, latency_ms=latency_ms)
                except Exception:
                    logger.error("AI provider failed")
                    if attempt == 2:
                        raise AIProviderError("Internal server error")
                    await asyncio.sleep(2 ** attempt)

    async def stream(self, messages: List[Dict[str, Any]], config: Dict[str, Any]) -> AsyncGenerator[str, None]:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": config.get("model", "gpt-3.5-turbo"),
            "messages": messages,
            "temperature": config.get("temperature", 0.7),
            "stream": True
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                async with client.stream("POST", url, headers=headers, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                if "choices" in data and len(data["choices"]) > 0:
                                    delta = data["choices"][0].get("delta", {})
                                    if "content" in delta:
                                        yield delta["content"]
                            except json.JSONDecodeError:
                                continue
            except Exception:
                logger.error("AI provider failed")
                raise AIProviderError("Internal server error")

    async def count_tokens(self, messages: List[Dict[str, Any]]) -> int:
        return sum(len(str(m.get("content", "")).split()) for m in messages)

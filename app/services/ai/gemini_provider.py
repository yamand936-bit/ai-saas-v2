import time
import httpx
import logging
import asyncio
import json
from typing import List, Dict, Any, AsyncGenerator
from app.services.ai.base_provider import BaseProvider, AIResponse, AIProviderError

logger = logging.getLogger(__name__)

class GeminiProvider(BaseProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    async def complete(self, messages: List[Dict[str, Any]], config: Dict[str, Any]) -> AIResponse:
        start_time = time.monotonic()
        model = config.get("model", "gemini-pro")
        url = f"{self.base_url}/models/{model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key
        }
        
        contents = []
        for m in messages:
            role = "user" if m.get("role") in ["user", "system"] else "model"
            contents.append({"role": role, "parts": [{"text": m.get("content", "")}]})
            
        payload = {"contents": contents}

        async with httpx.AsyncClient(timeout=30.0) as client:
            for attempt in range(3):
                try:
                    response = await client.post(url, headers=headers, json=payload)
                    response.raise_for_status()
                    data = response.json()
                    
                    content = data["candidates"][0]["content"]["parts"][0]["text"]
                    tokens_used = 0
                    latency_ms = int((time.monotonic() - start_time) * 1000)
                    
                    return AIResponse(content=content, tokens_used=tokens_used, latency_ms=latency_ms)
                except Exception:
                    logger.error("AI provider failed")
                    if attempt == 2:
                        raise AIProviderError("Internal server error")
                    await asyncio.sleep(2 ** attempt)

    async def stream(self, messages: List[Dict[str, Any]], config: Dict[str, Any]) -> AsyncGenerator[str, None]:
        model = config.get("model", "gemini-pro")
        url = f"{self.base_url}/models/{model}:streamGenerateContent?alt=sse"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key
        }
        
        contents = []
        for m in messages:
            role = "user" if m.get("role") in ["user", "system"] else "model"
            contents.append({"role": role, "parts": [{"text": m.get("content", "")}]})
            
        payload = {"contents": contents}

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                async with client.stream("POST", url, headers=headers, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            try:
                                data = json.loads(data_str)
                                if "candidates" in data and len(data["candidates"]) > 0:
                                    parts = data["candidates"][0].get("content", {}).get("parts", [])
                                    if parts and "text" in parts[0]:
                                        yield parts[0]["text"]
                            except json.JSONDecodeError:
                                continue
            except Exception:
                logger.error("AI provider failed")
                raise AIProviderError("Internal server error")

    async def count_tokens(self, messages: List[Dict[str, Any]]) -> int:
        return sum(len(str(m.get("content", "")).split()) for m in messages)

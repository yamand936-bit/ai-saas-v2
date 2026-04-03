import abc
from typing import List, Dict, Any, AsyncGenerator
from pydantic import BaseModel

class AIProviderError(Exception):
    pass

class AIResponse(BaseModel):
    content: str
    tokens_used: int
    latency_ms: int

class BaseProvider(abc.ABC):
    @abc.abstractmethod
    async def complete(self, messages: List[Dict[str, Any]], config: Dict[str, Any]) -> AIResponse:
        pass

    @abc.abstractmethod
    async def stream(self, messages: List[Dict[str, Any]], config: Dict[str, Any]) -> AsyncGenerator[str, None]:
        pass

    @abc.abstractmethod
    async def count_tokens(self, messages: List[Dict[str, Any]]) -> int:
        pass

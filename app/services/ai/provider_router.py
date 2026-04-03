import time
import logging
from typing import List, Dict, Any, AsyncGenerator
from app.services.ai.base_provider import BaseProvider, AIResponse, AIProviderError
from app.services.ai.openai_provider import OpenAIProvider
from app.services.ai.gemini_provider import GeminiProvider

logger = logging.getLogger(__name__)

class ProviderStatus:
    def __init__(self):
        self.failures = 0
        self.disabled_until = 0.0

class ProviderRouter:
    def __init__(self):
        self.providers: Dict[str, BaseProvider] = {}
        self.status: Dict[str, ProviderStatus] = {}

    def _get_provider(self, name: str, api_key: str) -> BaseProvider:
        if name not in self.providers:
            if name == "openai":
                self.providers[name] = OpenAIProvider(api_key=api_key)
            elif name == "gemini":
                self.providers[name] = GeminiProvider(api_key=api_key)
            else:
                raise ValueError(f"Unknown provider: {name}")
            self.status[name] = ProviderStatus()
        else:
            self.providers[name].api_key = api_key
        return self.providers[name]

    def _is_provider_available(self, name: str) -> bool:
        if name not in self.status:
            return True
        status = self.status[name]
        if status.disabled_until > time.monotonic():
            return False
        return True

    def _record_failure(self, name: str):
        if name not in self.status:
            self.status[name] = ProviderStatus()
        status = self.status[name]
        status.failures += 1
        if status.failures >= 3:
            logger.warning(f"Circuit breaker triggered for {name}. Disabling for 60s.")
            status.disabled_until = time.monotonic() + 60.0
            status.failures = 0

    def _record_success(self, name: str):
        if name in self.status:
            self.status[name].failures = 0

    async def complete(self, messages: List[Dict[str, Any]], settings: Dict[str, Any]) -> AIResponse:
        primary_name = settings.get("primary_provider", "openai")
        fallback_name = settings.get("fallback_provider", "gemini")
        
        api_keys = settings.get("api_keys", {})
        
        order = [primary_name, fallback_name]
        
        for provider_name in order:
            if not provider_name or provider_name not in api_keys:
                continue
                
            if not self._is_provider_available(provider_name):
                continue
                
            provider = self._get_provider(provider_name, api_keys[provider_name])
            
            try:
                response = await provider.complete(messages, settings.get(f"{provider_name}_config", {}))
                self._record_success(provider_name)
                return response
            except AIProviderError:
                logger.error("Provider %s failed", provider_name)
                self._record_failure(provider_name)
            except Exception:
                logger.error("Provider %s unexpectedly failed", provider_name)
                self._record_failure(provider_name)
                
        raise AIProviderError("All configured providers failed or are disabled")

    async def stream(self, messages: List[Dict[str, Any]], settings: Dict[str, Any]) -> AsyncGenerator[str, None]:
        primary_name = settings.get("primary_provider", "openai")
        fallback_name = settings.get("fallback_provider", "gemini")
        
        api_keys = settings.get("api_keys", {})
        
        order = [primary_name, fallback_name]
        
        for provider_name in order:
            if not provider_name or provider_name not in api_keys:
                continue
                
            if not self._is_provider_available(provider_name):
                continue
                
            provider = self._get_provider(provider_name, api_keys[provider_name])
            
            try:
                async for chunk in provider.stream(messages, settings.get(f"{provider_name}_config", {})):
                    yield chunk
                self._record_success(provider_name)
                return
            except AIProviderError:
                logger.error("Provider %s stream failed", provider_name)
                self._record_failure(provider_name)
            except Exception:
                logger.error("Provider %s stream unexpectedly failed", provider_name)
                self._record_failure(provider_name)
                
        raise AIProviderError("All configured providers failed or are disabled")

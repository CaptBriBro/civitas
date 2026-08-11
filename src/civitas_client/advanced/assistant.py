import json
import requests
from typing import Optional, Dict, Any

class AssistantConfig:
    def __init__(
        self,
        provider: str = "ollama",  # 'ollama', 'openai', 'custom'
        model_name: str = "llama3",
        api_base: str = "http://localhost:11434",
        api_key: Optional[str] = None,
        temperature: float = 0.2
    ):
        self.provider = provider
        self.model_name = model_name
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.temperature = temperature

class CivitasAssistant:
    """Wrapper di supporto per la generazione automatizzata assistita da LLM (Ollama, OpenAI, Custom HTTP)."""

    def __init__(self, config: Optional[AssistantConfig] = None):
        self.config = config or AssistantConfig()

    def generate(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invia un prompt all'assistente configurato e restituisce il testo generato."""
        if self.config.provider == "ollama":
            return self._call_ollama(prompt, system_prompt)
        elif self.config.provider == "openai":
            return self._call_openai(prompt, system_prompt)
        else:
            return self._call_custom(prompt, system_prompt)

    def _call_ollama(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        url = f"{self.config.api_base}/api/generate"
        payload = {
            "model": self.config.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": self.config.temperature}
        }
        if system_prompt:
            payload["system"] = system_prompt
        try:
            resp = requests.post(url, json=payload, timeout=60)
            resp.raise_for_status()
            return resp.json().get("response", "")
        except Exception as e:
            return f"[Ollama Assistant Error]: {e}"

    def _call_openai(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        url = f"{self.config.api_base}/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.config.api_key}"} if self.config.api_key else {}
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.config.model_name,
            "messages": messages,
            "temperature": self.config.temperature
        }
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            return f"[OpenAI Assistant Error]: {e}"

    def _call_custom(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        url = f"{self.config.api_base}/generate"
        payload = {"prompt": prompt, "system": system_prompt}
        try:
            resp = requests.post(url, json=payload, timeout=60)
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            return f"[Custom Assistant Error]: {e}"

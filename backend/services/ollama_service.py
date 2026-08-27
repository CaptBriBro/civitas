import httpx
import psutil
import platform
from typing import Dict, Any, List, Optional

# Curated catalog of popular Ollama models for Civitas users
OLLAMA_MODEL_CATALOG = [
    {"name": "llama3.2:1b", "size": "1.3 GB", "params": "1B", "description": "Meta Llama 3.2 – Leggero e veloce, ideale per hardware limitato.", "category": "Generale"},
    {"name": "llama3.2:3b", "size": "2.0 GB", "params": "3B", "description": "Meta Llama 3.2 – Ottimo bilanciamento qualità/velocità.", "category": "Generale"},
    {"name": "llama3.1:8b", "size": "4.7 GB", "params": "8B", "description": "Meta Llama 3.1 – Modello versatile per analisi e generazione testuale.", "category": "Generale"},
    {"name": "llama3.3:70b", "size": "40 GB", "params": "70B", "description": "Meta Llama 3.3 – Modello grande per compiti complessi (richiede molta RAM).", "category": "Generale"},
    {"name": "gemma3:4b", "size": "3.3 GB", "params": "4B", "description": "Google Gemma 3 – Modello compatto e preciso, multilingue.", "category": "Generale"},
    {"name": "gemma3:12b", "size": "8.1 GB", "params": "12B", "description": "Google Gemma 3 – Qualità eccellente per analisi giuridica.", "category": "Generale"},
    {"name": "gemma3:27b", "size": "17 GB", "params": "27B", "description": "Google Gemma 3 – Massima qualità Google, compiti professionali.", "category": "Generale"},
    {"name": "qwen3:8b", "size": "5.2 GB", "params": "8B", "description": "Alibaba Qwen 3 – Eccellente per ragionamento e compiti strutturati.", "category": "Ragionamento"},
    {"name": "qwen3:14b", "size": "9.0 GB", "params": "14B", "description": "Alibaba Qwen 3 – Ragionamento avanzato e multilingue.", "category": "Ragionamento"},
    {"name": "qwen3:32b", "size": "20 GB", "params": "32B", "description": "Alibaba Qwen 3 – Qualità top per analisi legale avanzata.", "category": "Ragionamento"},
    {"name": "qwen2.5-coder:7b", "size": "4.7 GB", "params": "7B", "description": "Alibaba Qwen 2.5 Coder – Specializzato in codice e JSON.", "category": "Codice"},
    {"name": "qwen2.5-coder:14b", "size": "9.0 GB", "params": "14B", "description": "Alibaba Qwen 2.5 Coder – Generazione patch e JSON strutturato.", "category": "Codice"},
    {"name": "deepseek-r1:8b", "size": "4.9 GB", "params": "8B", "description": "DeepSeek R1 – Ragionamento passo-passo, analisi normativa.", "category": "Ragionamento"},
    {"name": "deepseek-r1:14b", "size": "9.0 GB", "params": "14B", "description": "DeepSeek R1 – Ragionamento avanzato e catene logiche.", "category": "Ragionamento"},
    {"name": "phi4:14b", "size": "9.1 GB", "params": "14B", "description": "Microsoft Phi-4 – Modello compatto con elevata precisione.", "category": "Generale"},
    {"name": "mistral:7b", "size": "4.1 GB", "params": "7B", "description": "Mistral AI – Modello europeo veloce e versatile.", "category": "Generale"},
    {"name": "mistral-small:24b", "size": "14 GB", "params": "24B", "description": "Mistral Small – Alta qualità per testi in lingua italiana.", "category": "Generale"},
    {"name": "nemotron-nano:4b", "size": "3.1 GB", "params": "4B", "description": "NVIDIA Nemotron Nano – Leggero ed efficiente.", "category": "Generale"},
    {"name": "nomic-embed-text", "size": "274 MB", "params": "137M", "description": "Nomic Embed – Modello di embedding per ricerca semantica.", "category": "Embedding"},
    {"name": "mxbai-embed-large", "size": "670 MB", "params": "335M", "description": "MixedBread Embed Large – Embedding ad alta qualità.", "category": "Embedding"},
]


class OllamaService:
    @staticmethod
    async def check_status(ollama_url: str) -> Dict[str, Any]:
        url = ollama_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{url}/api/tags")
                if res.status_code == 200:
                    models_data = res.json().get("models", [])
                    return {
                        "active": True,
                        "url": url,
                        "model_count": len(models_data),
                        "models": [m.get("name") for m in models_data]
                    }
        except Exception as e:
            return {
                "active": False,
                "url": url,
                "error": str(e),
                "model_count": 0,
                "models": []
            }
        return {"active": False, "url": url, "model_count": 0, "models": []}

    @staticmethod
    def get_hardware_benchmark() -> Dict[str, Any]:
        mem = psutil.virtual_memory()
        total_ram_gb = round(mem.total / (1024 ** 3), 1)
        cpu_cores = psutil.cpu_count(logical=True)
        cpu_freq = round(psutil.cpu_freq().current / 1000, 2) if psutil.cpu_freq() else 0.0
        sys_os = platform.system()

        if total_ram_gb < 8:
            recommendation = "Low RAM (<8GB): Consigliati modelli leggeri 1B-3B (es. llama3.2:1b, qwen2.5:1.5b)."
            recommended_sizes = ["1B", "3B"]
        elif total_ram_gb < 16:
            recommendation = "Medium RAM (8-16GB): Consigliati modelli 7B-8B (es. llama3.2:3b, llama3.1:8b, qwen2.5-coder:7b)."
            recommended_sizes = ["1B", "3B", "7B", "8B"]
        elif total_ram_gb < 32:
            recommendation = "High RAM (16-32GB): Consigliati modelli 8B-14B (es. llama3.1:8b, qwen2.5:14b, codegen)."
            recommended_sizes = ["7B", "8B", "14B"]
        else:
            recommendation = "Very High RAM (32GB+): Prestazioni ottimali anche per modelli 14B-32B+."
            recommended_sizes = ["7B", "8B", "14B", "32B"]

        return {
            "ram_total_gb": total_ram_gb,
            "ram_available_gb": round(mem.available / (1024 ** 3), 1),
            "ram_used_percent": mem.percent,
            "cpu_cores": cpu_cores,
            "cpu_freq_ghz": cpu_freq,
            "os": sys_os,
            "recommendation": recommendation,
            "recommended_sizes": recommended_sizes
        }

    @staticmethod
    async def list_models(ollama_url: str) -> List[Dict[str, Any]]:
        url = ollama_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{url}/api/tags")
                if res.status_code == 200:
                    return res.json().get("models", [])
        except Exception:
            return []
        return []

    @staticmethod
    def get_model_catalog(installed_models: List[str]) -> List[Dict[str, Any]]:
        """Returns the curated catalog with installed status."""
        installed_set = set()
        for m in installed_models:
            installed_set.add(m)
            # Also match without tag (e.g. "llama3.1:latest" matches "llama3.1")
            if ":" in m:
                installed_set.add(m.split(":")[0])

        catalog = []
        for entry in OLLAMA_MODEL_CATALOG:
            is_installed = entry["name"] in installed_set
            # Also check base name
            base = entry["name"].split(":")[0] if ":" in entry["name"] else entry["name"]
            if not is_installed:
                is_installed = any(base in inst for inst in installed_set)
            catalog.append({**entry, "installed": is_installed})
        return catalog

    @staticmethod
    async def pull_model(ollama_url: str, model_name: str) -> Dict[str, Any]:
        url = ollama_url.rstrip("/")
        try:
            # Pull can take a very long time (minutes for large models)
            async with httpx.AsyncClient(timeout=600.0) as client:
                res = await client.post(f"{url}/api/pull", json={"name": model_name, "stream": False})
                if res.status_code == 200:
                    return {"status": "success", "message": f"Modello '{model_name}' scaricato con successo."}
                return {"status": "error", "message": res.text}
        except httpx.TimeoutException:
            return {"status": "error", "message": f"Timeout durante il download di '{model_name}'. Il modello potrebbe essere troppo grande. Prova da terminale con: ollama pull {model_name}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    @staticmethod
    async def generate_chat(ollama_url: str, model: str, prompt: str, system_prompt: Optional[str] = None, timeout: float = 180.0) -> Dict[str, Any]:
        url = ollama_url.rstrip("/")
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                res = await client.post(f"{url}/api/generate", json=payload)
                if res.status_code == 200:
                    try:
                        data = res.json()
                        return {
                            "status": "success",
                            "response": data.get("response", ""),
                            "model": data.get("model", model),
                            "total_duration_ms": round(data.get("total_duration", 0) / 1_000_000),
                            "eval_count": data.get("eval_count", 0)
                        }
                    except Exception as parse_err:
                        return {"status": "error", "message": f"Errore parsing JSON da Ollama: {str(parse_err)}. Risposta: {res.text[:200]}"}
                return {"status": "error", "message": f"HTTP {res.status_code}: {res.text[:500]}"}
        except httpx.TimeoutException:
            return {"status": "error", "message": f"Timeout {timeout}s durante la generazione AI Engine."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    @staticmethod
    def generate_chat_sync(ollama_url: str, model: str, prompt: str, system_prompt: Optional[str] = None, timeout: float = 180.0) -> Dict[str, Any]:
        import requests
        url = ollama_url.rstrip("/")
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            res = requests.post(f"{url}/api/generate", json=payload, timeout=(10.0, timeout))
            if res.status_code == 200:
                try:
                    data = res.json()
                    return {
                        "status": "success",
                        "response": data.get("response", ""),
                        "model": data.get("model", model),
                        "total_duration_ms": round(data.get("total_duration", 0) / 1_000_000),
                        "eval_count": data.get("eval_count", 0)
                    }
                except Exception as parse_err:
                    return {"status": "error", "message": f"Errore parsing JSON da Ollama: {str(parse_err)}. Risposta: {res.text[:200]}"}
            return {"status": "error", "message": f"HTTP {res.status_code}: {res.text[:500]}"}
        except requests.Timeout:
            return {"status": "error", "message": f"Timeout {timeout}s durante la generazione AI Engine."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

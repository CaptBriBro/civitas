import os
import json
from pathlib import Path
from typing import Optional

CONFIG_DIR = Path.home() / ".civitas"
CONFIG_FILE = CONFIG_DIR / "config.json"

class ClientConfig:
    def __init__(self, base_url: Optional[str] = None, api_key: Optional[str] = None, timeout: int = 30):
        self.base_url = base_url or os.getenv("CIVITAS_BASE_URL", "http://localhost:8030/api/v1")
        self.api_key = api_key or os.getenv("CIVITAS_API_KEY")
        self.timeout = timeout

        if not api_key and CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "api_key" in data and not self.api_key:
                        self.api_key = data["api_key"]
                    if "base_url" in data and not base_url:
                        self.base_url = data["base_url"]
            except Exception:
                pass

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "base_url": self.base_url,
            "api_key": self.api_key
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

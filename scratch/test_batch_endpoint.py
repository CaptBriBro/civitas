import json
import requests
from civitas_client.config import ClientConfig

cfg = ClientConfig()
headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}

payload = {
    "act_id": "ACT-CODICE-CIVILE",
    "articles": [
        {
            "article_num": 1219,
            "rubrica": "Costituzione in mora",
            "text": "Il debitore è costituito in mora mediante intimazione o richiesta fatta per iscritto."
        }
    ],
    "reason": "Importazione articolo 1219"
}

resp = requests.post("http://localhost:8030/api/v1/contributions/batch-articles", json=payload, headers=headers)
print("STATUS:", resp.status_code)
print("BODY:", resp.text)

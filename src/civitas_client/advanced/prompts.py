import hashlib
from typing import Dict, Any, Optional
from civitas_client.raw.public import RawPublicClient

class PromptManager:
    """Gestore dinamico dei prompt di sistema con download dal server Civitas e supporto alla personalizzazione locale."""

    def __init__(self, raw_public: Optional[RawPublicClient] = None):
        self.public_client = raw_public or RawPublicClient()
        self._server_prompts: Dict[str, Dict[str, Any]] = {}
        self._custom_overrides: Dict[str, str] = {}
        self.sync_prompts_from_server()

    def sync_prompts_from_server(self):
        """Scarica i prompt di sistema aggiornati direttamente dal server Civitas."""
        try:
            res = self.public_client.get_system_prompts()
            prompts = res.get("prompts", [])
            for p in prompts:
                key = p.get("key")
                if key:
                    self._server_prompts[key] = p
        except Exception:
            # Standard local fallbacks if server offline during init
            pass

    def get_prompt_text(self, key: str, fallback_template: Optional[str] = None) -> str:
        """Restituisce il testo del prompt (personalizzato se presente, altrimenti scaricato dal server)."""
        if key in self._custom_overrides:
            return self._custom_overrides[key]
        if key in self._server_prompts:
            return self._server_prompts[key].get("template", "")
        return fallback_template or ""

    def set_custom_prompt(self, key: str, custom_text: str):
        """Permette all'utente o all'assistente AI di modificare ed evidenziare un prompt personalizzato."""
        self._custom_overrides[key] = custom_text

    def clear_custom_prompt(self, key: str):
        """Rimuove la personalizzazione locale per tornare al prompt predefinito del server."""
        self._custom_overrides.pop(key, None)

    def get_active_prompt_info(self, key: str, fallback_template: Optional[str] = None) -> Dict[str, Any]:
        """Restituisce le informazioni dettagliate sul prompt di sistema in uso."""
        is_custom = key in self._custom_overrides
        text = self.get_prompt_text(key, fallback_template=fallback_template)
        prompt_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        server_info = self._server_prompts.get(key, {})
        version = server_info.get("version", "1.0.0")

        return {
            "prompt_key": key,
            "prompt_source": "custom" if is_custom else "server",
            "prompt_version": version,
            "prompt_hash": prompt_hash,
            "prompt_text_preview": text[:200] + ("..." if len(text) > 200 else ""),
            "custom_modified": is_custom,
            "full_text": text
        }

    def get_metadata_payload(self, key: str, fallback_template: Optional[str] = None) -> Dict[str, Any]:
        """Formatta il dizionario metadata per l'invio della proposta al backend."""
        info = self.get_active_prompt_info(key, fallback_template=fallback_template)
        return {
            "prompt_key": info["prompt_key"],
            "prompt_source": info["prompt_source"],
            "prompt_version": info["prompt_version"],
            "prompt_hash": info["prompt_hash"],
            "prompt_text_preview": info["prompt_text_preview"],
            "custom_modified": info["custom_modified"]
        }


class PromptTemplates:
    """Templates predefiniti di riserva per gli assistenti Civitas."""

    SYSTEM_LEGAL_EXPERT = (
        "Sei un assistente esperto in modellazione giuridica formale per la piattaforma Civitas. "
        "Il tuo compito è convertire fonti normative o testi legali in JSON Patch RFC 6902 pulite ed accurate."
    )

    DRAFT_RULE_PATCH_PROMPT = """
Converti il seguente testo normativo in una struttura formale per Civitas (LEGAL_RULE).

Testo Normativo:
"{legal_text}"

Genera esclusivamente un array JSON Patch (RFC 6902) valido nel seguente formato:
[
  {{
    "op": "replace",
    "path": "/data/name",
    "value": "Titolo formalizzato della regola"
  }},
  {{
    "op": "replace",
    "path": "/data/conditions",
    "value": ["Condizione 1", "Condizione 2"]
  }},
  {{
    "op": "replace",
    "path": "/data/effects",
    "value": [{{"type": "OBLIGATION", "description": "Descrizione dell'effetto"}}]
  }}
]
"""

    PROPOSAL_REVIEW_SUMMARY_PROMPT = """
Analizza la seguente proposta di modifica per l'oggetto {target_type} ({target_id}).

Patch applicata:
{patch_json}

Motivazioni fornite dai contributori:
{reasons}

Genera una sintesi chiara di 3 frasi per il Reviewer evidenziando:
1. Il cambio semantico apportato.
2. I potenziali rischi o conflitti.
3. Raccomandazione finale (APPROVE/REJECT/REVISE).
"""

import json
from typing import Optional, Dict, Any, List
from civitas_client.raw.private import RawPrivateClient
from civitas_client.raw.public import RawPublicClient
from civitas_client.advanced.assistant import CivitasAssistant
from civitas_client.advanced.prompts import PromptManager, PromptTemplates

class AdvancedWorkflows:
    """Funzioni ad alto livello che combinano i client Raw, il PromptManager ed l'Assistente AI per workflow complessi."""

    def __init__(
        self,
        private_client: Optional[RawPrivateClient] = None,
        assistant: Optional[CivitasAssistant] = None,
        prompt_manager: Optional[PromptManager] = None,
    ):
        self.private = private_client or RawPrivateClient()
        self.public = RawPublicClient(config=self.private.config)
        self.assistant = assistant or CivitasAssistant()
        self.prompt_manager = prompt_manager or PromptManager(raw_public=self.public)

    def auto_draft_and_submit(
        self,
        legal_text: str,
        target_type: str = "LEGAL_RULE",
        target_id: Optional[str] = None,
        reason: Optional[str] = None,
        custom_prompt_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Usa l'assistente per convertire testo normativo grezzo in una patch JSON ed invia la Contribution allegando i metadata del prompt."""
        prompt_key = "legal_rule_extraction"
        if custom_prompt_text:
            self.prompt_manager.set_custom_prompt(prompt_key, custom_prompt_text)

        sys_prompt = self.prompt_manager.get_prompt_text(prompt_key, fallback_template=PromptTemplates.SYSTEM_LEGAL_EXPERT)
        user_prompt = f"Converti il seguente testo normativo in JSON Patch RFC 6902:\n\"{legal_text}\""

        response_str = self.assistant.generate(user_prompt, system_prompt=sys_prompt)

        # Parse JSON array response
        try:
            start_idx = response_str.find("[")
            end_idx = response_str.rfind("]") + 1
            if start_idx != -1 and end_idx != -1:
                patch = json.loads(response_str[start_idx:end_idx])
            else:
                raise ValueError("Nessun array JSON trovato nella risposta dell'assistente.")
        except Exception:
            patch = [{"op": "replace", "path": "/data/name", "value": legal_text[:100]}]

        final_reason = reason or f"Bozza generata automaticamente da testo normativo: '{legal_text[:60]}...'"
        prompt_meta = self.prompt_manager.get_metadata_payload(prompt_key, fallback_template=sys_prompt)

        return self.private.submit_contribution(
            target_type=target_type,
            target_id=target_id,
            operation="UPDATE" if target_id else "CREATE",
            patch=patch,
            reason=final_reason,
            prompt_metadata=prompt_meta
        )

    def generate_proposal_review_summary(self, proposal_id: str, custom_prompt_text: Optional[str] = None) -> str:
        """Recupera la proposta ed usa l'assistente AI per sintetizzare l'impatto ed i rischi per il reviewer."""
        prompt_key = "proposal_review_summary"
        if custom_prompt_text:
            self.prompt_manager.set_custom_prompt(prompt_key, custom_prompt_text)

        sys_prompt = self.prompt_manager.get_prompt_text(prompt_key, fallback_template=PromptTemplates.PROPOSAL_REVIEW_SUMMARY_PROMPT)

        proposal = self.private.get_proposal(proposal_id)
        patch_str = json.dumps(proposal.get("canonical_patch", []), indent=2)
        reasons_str = "\n".join([c.get("reason", "") for c in proposal.get("contributions", [])])

        formatted_prompt = sys_prompt.format(
            target_type=proposal.get("target_type", ""),
            target_id=proposal.get("target_id", ""),
            patch_json=patch_str,
            reasons=reasons_str
        )
        return self.assistant.generate(formatted_prompt)

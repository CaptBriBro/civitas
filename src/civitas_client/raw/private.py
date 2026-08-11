import requests
from typing import Optional, Dict, Any, List
from civitas_client.config import ClientConfig
from civitas_client.exceptions import ApiError, AuthenticationError

class RawPrivateClient:
    """Client per chiamate API autenticate (richiede API Key li_live_... o JWT Bearer token)."""

    def __init__(self, api_key: Optional[str] = None, config: Optional[ClientConfig] = None):
        self.config = config or ClientConfig()
        self.api_key = api_key or self.config.api_key
        if not self.api_key:
            raise AuthenticationError("API Key non trovata. Imposta CIVITAS_API_KEY o passa api_key nel costruttore.")

    def _request(self, method: str, path: str, json_data: Optional[Dict[str, Any]] = None, params: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self.config.base_url.rstrip('/')}{path}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "X-API-Key": self.api_key,
        }
        try:
            resp = requests.request(method, url, json=json_data, params=params, headers=headers, timeout=self.config.timeout)
            if resp.status_code in (401, 403):
                raise AuthenticationError(f"Errore di autenticazione [{resp.status_code}]: {resp.text}")
            if not resp.ok:
                detail = resp.json().get("detail") if resp.headers.get("content-type", "").startswith("application/json") else resp.text
                raise ApiError(resp.status_code, str(detail), resp.text)
            return resp.json()
        except requests.RequestException as e:
            raise ApiError(500, f"HTTP Connection failure: {e}")

    # --- CONTRIBUTIONS ---
    def submit_contribution(
        self,
        target_type: str,
        operation: str,
        patch: List[Dict[str, Any]],
        reason: str,
        target_id: Optional[str] = None,
        task_id: Optional[str] = None,
        base_version: Optional[int] = None,
        prompt_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Invia un contributo con JSON Patch (RFC 6902) e metadata sul prompt di sistema utilizzato dall'assistente."""
        payload = {
            "target_type": target_type,
            "operation": operation,
            "patch": patch,
            "reason": reason,
        }
        if target_id:
            payload["target_id"] = target_id
        if task_id:
            payload["task_id"] = task_id
        if base_version is not None:
            payload["base_version"] = base_version
        if prompt_metadata:
            payload["prompt_metadata"] = prompt_metadata

        return self._request("POST", "/contributions", json_data=payload)

    def get_my_contributions(self) -> List[Dict[str, Any]]:
        """Restituisce l'elenco dei contributi inviati dall'utente corrente."""
        return self._request("GET", "/contributions/me")

    def withdraw_contribution(self, contribution_id: str) -> Dict[str, Any]:
        """Ritira un contributo inviato."""
        return self._request("POST", f"/contributions/{contribution_id}/withdraw")

    # --- PROPOSALS ---
    def list_proposals(self, status_filter: Optional[str] = None, target_type: Optional[str] = None, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Elenca le proposte di modifica aggregate."""
        params = {"limit": limit, "offset": offset}
        if status_filter:
            params["status_filter"] = status_filter
        if target_type:
            params["target_type"] = target_type
        return self._request("GET", "/proposals", params=params)

    def get_proposal(self, proposal_id: str) -> Dict[str, Any]:
        """Ottiene i dettagli, contributori e report AI di una proposta."""
        return self._request("GET", f"/proposals/{proposal_id}")

    # --- REVIEWS ---
    def get_review_queue(self, target_type: Optional[str] = None, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Ottiene la Review Queue per i Reviewer."""
        params = {"limit": limit, "offset": offset}
        if target_type:
            params["target_type"] = target_type
        return self._request("GET", "/reviews/queue", params=params)

    def submit_review(self, proposal_id: str, decision: str, reason: str) -> Dict[str, Any]:
        """Invia una decisione di revisione (APPROVE / REJECT)."""
        return self._request("POST", f"/proposals/{proposal_id}/reviews", json_data={"decision": decision, "reason": reason})

    # --- TASKS & PROPAGATION ---
    def list_tasks(self, status_filter: Optional[str] = None, target_type: Optional[str] = None, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Elenca i task di revisione e propagazione."""
        params = {"limit": limit, "offset": offset}
        if status_filter:
            params["status_filter"] = status_filter
        if target_type:
            params["target_type"] = target_type
        return self._request("GET", "/tasks", params=params)

    def resolve_task(self, task_id: str, resolution_type: str, accepted_proposal_ids: List[str], reason: str) -> Dict[str, Any]:
        """Risolve un task (NO_CHANGE o CHANGED)."""
        payload = {
            "resolution_type": resolution_type,
            "accepted_proposal_ids": accepted_proposal_ids,
            "reason": reason,
        }
        return self._request("POST", f"/tasks/{task_id}/resolve", json_data=payload)

    # --- API KEYS ---
    def create_api_key(self, name: str, scopes: Optional[List[str]] = None) -> Dict[str, Any]:
        """Genera una nuova API Key personalizzata."""
        return self._request("POST", "/auth/api-keys", json_data={"name": name, "scopes": scopes or ["read", "contribute"]})

    def list_api_keys(self) -> List[Dict[str, Any]]:
        """Elenca le API Keys dell'utente."""
        return self._request("GET", "/auth/api-keys")

    def revoke_api_key(self, key_id: str) -> Dict[str, Any]:
        """Revoca un'API Key."""
        return self._request("DELETE", f"/auth/api-keys/{key_id}")

    def propose_batch_articles(self, act_id: str, articles: List[Dict[str, Any]], reason: str, prompt_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Invia in batch una lista di articoli scaricati in locale per un determinato codice normativo."""
        payload = {
            "act_id": act_id,
            "articles": articles,
            "reason": reason,
        }
        if prompt_metadata:
            payload["prompt_metadata"] = prompt_metadata
        return self._request("POST", "/contributions/batch-articles", json_data=payload)

    def get_my_reputation(self) -> Dict[str, Any]:
        """Ottiene il punteggio CMP, il livello ed il progresso del profilo utente corrente."""
        return self._request("GET", "/reputation/me")

    def get_reputation_config(self) -> Dict[str, Any]:
        """Ottiene la configurazione attiva dei punti e dei livelli (Riservato Admin/Master)."""
        return self._request("GET", "/admin/reputation-config")

    def update_reputation_config(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Aggiorna dinamicamente la matrice dei punti ed i livelli (Riservato Admin/Master)."""
        return self._request("PUT", "/admin/reputation-config", json_data=config_data)

    def revoke_proposal_approval(self, proposal_id: str, reason: str = "Approvazione annullata e segnalata come errore") -> Dict[str, Any]:
        """Annulla l'approvazione di una proposta e decurta il punteggio al contributore."""
        return self._request("POST", f"/proposals/{proposal_id}/revoke", params={"reason": reason})




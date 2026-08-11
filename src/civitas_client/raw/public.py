import requests
from typing import Optional, Dict, Any, List
from civitas_client.config import ClientConfig
from civitas_client.exceptions import ApiError

class RawPublicClient:
    """Client per chiamate API pubbliche che non richiedono token di autenticazione."""
    
    def __init__(self, config: Optional[ClientConfig] = None):
        self.config = config or ClientConfig()

    def _request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self.config.base_url.rstrip('/')}{path}"
        try:
            resp = requests.request(method, url, params=params, timeout=self.config.timeout)
            if not resp.ok:
                detail = resp.json().get("detail") if resp.headers.get("content-type", "").startswith("application/json") else resp.text
                raise ApiError(resp.status_code, str(detail), resp.text)
            return resp.json()
        except requests.RequestException as e:
            raise ApiError(500, f"HTTP Connection failure: {e}")

    def search(self, query: str, type_filter: Optional[str] = None, limit: int = 20) -> Dict[str, Any]:
        """Cerca oggetti di conoscenza tramite query testuale."""
        params = {"q": query, "limit": limit}
        if type_filter:
            params["type"] = type_filter
        return self._request("GET", "/public/search", params=params)

    def list_objects(self, object_type: Optional[str] = None, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Elenca gli oggetti di conoscenza presenti nella KB."""
        params = {"limit": limit, "offset": offset}
        if object_type:
            params["object_type"] = object_type
        return self._request("GET", "/public/objects", params=params)

    def get_object(self, id_or_public_id: str) -> Dict[str, Any]:
        """Ottiene i dettagli dell'oggetto e la sua versione corrente."""
        return self._request("GET", f"/public/objects/{id_or_public_id}")

    def get_object_versions(self, id_or_public_id: str) -> Dict[str, Any]:
        """Ottiene la cronologia immutabile di tutte le versioni di un oggetto."""
        return self._request("GET", f"/public/objects/{id_or_public_id}/versions")

    def compare_versions(self, id_or_public_id: str, v1: int, v2: int) -> Dict[str, Any]:
        """Esegue il confronto semantico RFC 6902 tra due versioni dell'oggetto."""
        return self._request("GET", f"/public/objects/{id_or_public_id}/compare", params={"v1": v1, "v2": v2})

    def get_relations(self, target_id: Optional[str] = None) -> Dict[str, Any]:
        """Ottiene il grafo o l'elenco delle relazioni ontologiche."""
        params = {}
        if target_id:
            params["target_id"] = target_id
        return self._request("GET", "/public/relations", params=params)

    def list_releases(self, limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        """Elenca le Release pubblicate della Knowledge Base."""
        return self._request("GET", "/releases", params={"limit": limit, "offset": offset})

    def get_coverage(self, act_id: Optional[str] = None) -> Dict[str, Any]:
        """Ottiene il report di copertura degli articoli presenti vs mancanti nei codici."""
        params = {}
        if act_id:
            params["act_id"] = act_id
        return self._request("GET", "/public/coverage", params=params)

    def get_missing_articles(self, act_id: str) -> Dict[str, Any]:
        """Ottiene l'elenco dettagliato degli articoli mancanti e il template di importazione per un codice."""
        return self._request("GET", f"/public/coverage/{act_id}/missing")

    def get_system_prompts(self) -> Dict[str, Any]:
        """Scarica l'elenco dei prompt di sistema ufficiali registrati sul server Civitas."""
        return self._request("GET", "/prompts")

    def get_system_prompt(self, prompt_key: str) -> Dict[str, Any]:
        """Scarica un determinato prompt di sistema del server dal suo identificativo."""
        return self._request("GET", f"/prompts/{prompt_key}")

    def get_leaderboard(self, limit: int = 50) -> Dict[str, Any]:
        """Ottiene la classifica pubblica dei contributori della piattaforma Civitas."""
        return self._request("GET", "/reputation/leaderboard", params={"limit": limit})




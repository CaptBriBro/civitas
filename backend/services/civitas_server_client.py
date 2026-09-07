import httpx
from typing import Dict, Any, List, Optional

def _get_base_url(server_url: str) -> str:
    target = server_url.rstrip("/")
    if not target.endswith("/api/v1"):
        target = f"{target}/api/v1"
    return target

class CivitasServerClient:
    @staticmethod
    async def test_connection(server_url: str) -> Dict[str, Any]:
        target = server_url.rstrip("/")
        base_url = _get_base_url(server_url)
        urls_to_try = [f"{base_url}/health/live", f"{target}/openapi.json", f"{base_url}/openapi.json", target]
        for url in urls_to_try:
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    res = await client.get(url)
                    if res.status_code in [200, 201]:
                        return {
                            "connected": True,
                            "server_url": server_url,
                            "status": "online",
                            "details": res.json() if "json" in res.headers.get("content-type", "") else "OK"
                        }
            except Exception:
                continue
        return {
            "connected": False,
            "server_url": server_url,
            "status": "offline",
            "details": "Impossibile raggiungere il server Civitas."
        }

    @staticmethod
    async def fetch_official_prompts(server_url: str) -> List[Dict[str, Any]]:
        target = _get_base_url(server_url)
        endpoint = f"{target}/prompts"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(endpoint)
                if res.status_code == 200:
                    data = res.json()
                    prompts_list = data.get("prompts", [])
                    return prompts_list
        except Exception:
            return []
        return []

    @staticmethod
    async def fetch_official_tasks(server_url: str) -> List[Dict[str, Any]]:
        target = _get_base_url(server_url)
        endpoint = f"{target}/tasks"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(endpoint)
                if res.status_code == 200:
                    data = res.json()
                    tasks_list = data.get("items", [])
                    return tasks_list
        except Exception:
            return []
        return []

    @staticmethod
    async def fetch_available_generated_tasks(server_url: str) -> List[Dict[str, Any]]:
        target = _get_base_url(server_url)
        endpoint = f"{target}/tasks/available"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(endpoint)
                if res.status_code == 200:
                    data = res.json()
                    return data.get("tasks", [])
        except Exception as e:
            print(f"Error fetching generated tasks from server: {e}")
            return []
        return []

    @staticmethod
    async def submit_proposal(server_url: str, token: str, proposal_data: Dict[str, Any]) -> Dict[str, Any]:
        target = _get_base_url(server_url)
        effective_token = token if (token and token != "dev_token") else "dev-token-master"
        headers = {
            "Authorization": f"Bearer {effective_token}",
            "Content-Type": "application/json"
        }
        endpoint = f"{target}/proposals"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(endpoint, json=proposal_data, headers=headers)
                if res.status_code in [200, 201]:
                    return {"success": True, "data": res.json()}
                return {"success": False, "error": f"HTTP {res.status_code}: {res.text}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    async def check_proposal_remote_status(server_url: str, proposal_id: Optional[str] = None, target_id: Optional[str] = None) -> Dict[str, Any]:
        """Check if proposal exists on civitas_backend and get its latest status."""
        target = _get_base_url(server_url)
        try:
            async with httpx.AsyncClient(timeout=0.5) as client:
                if proposal_id:
                    res = await client.get(f"{target}/proposals/{proposal_id}")
                    if res.status_code == 200:
                        return {"exists": True, "data": res.json()}
                    elif res.status_code == 404:
                        return {"exists": False, "reason": "DELETED"}

                if target_id:
                    res = await client.get(f"{target}/proposals?target_id={target_id}")
                    if res.status_code == 200:
                        items = res.json().get("items", [])
                        if items:
                            return {"exists": True, "data": items[0]}
                        return {"exists": False, "reason": "NOT_FOUND"}
        except Exception as e:
            return {"exists": True, "error": str(e)}

        return {"exists": False, "reason": "NOT_FOUND"}

    @staticmethod
    async def fetch_user_profile(server_url: str, token: str) -> Optional[Dict[str, Any]]:
        """Fetch current user profile (username, email) using user_token."""
        target = _get_base_url(server_url)
        headers = {"Authorization": f"Bearer {token}"}
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                res = await client.get(f"{target}/auth/me", headers=headers)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            return None
        return None

    @staticmethod
    async def fetch_server_proposals(server_url: str) -> List[Dict[str, Any]]:
        """Fetch all proposals from Civitas Server with supporters and status."""
        target = _get_base_url(server_url)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{target}/proposals")
                if res.status_code == 200:
                    data = res.json()
                    return data.get("items", [])
        except Exception:
            return []
        return []

    @staticmethod
    async def compare_proposals(server_url: str, proposal_a_id: str, proposal_b_id: str) -> Optional[Dict[str, Any]]:
        """Compare two proposals on Civitas Server (consensus, differences, broken links/relations)."""
        target = _get_base_url(server_url)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{target}/proposals/{proposal_a_id}/compare/{proposal_b_id}")
                if res.status_code == 200:
                    return res.json()
        except Exception:
            return None
        return None





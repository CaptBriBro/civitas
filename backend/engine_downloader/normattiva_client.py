"""Client HTTP per Normattiva: sessione con cookie, rate-limit, retry, dump raw.
Copiato da civitas_engine per indipendenza del client.
"""

from __future__ import annotations
import hashlib
import random
import re
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional, Union
import requests
from .enums import RawFormat

@dataclass
class RawDocument:
    content: str
    raw_format: RawFormat
    source_uri: str
    checksum: str
    saved_path: Optional[str] = None

class NormattivaError(RuntimeError):
    pass

def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()

def _is_error_page(text: str) -> bool:
    head = text[:4000].lower()
    return "<title>normattiva - errore" in head or "pagina non trovata" in head

class NormattivaClient:
    def __init__(
        self,
        base_url: str = "https://www.normattiva.it",
        rate_limit_seconds: float = 0.3,
        max_retries: int = 3,
        timeout_seconds: int = 10,
        user_agent: Optional[str] = None,
        session: Optional[requests.Session] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.rate_limit = rate_limit_seconds
        self.max_retries = max_retries
        self.timeout = timeout_seconds
        self.session = session or requests.Session()
        ua = user_agent or "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 CivitasClient/2.1"
        self.session.headers.update({"User-Agent": ua})
        self._warmed_urn: Optional[str] = None
        self._last_request = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)

    def _get(self, url: str, expect: str = "html", urn: Optional[str] = None) -> str:
        if urn:
            self.warmup(urn)
        max_retries = self.max_retries
        last_exc: Optional[Exception] = None
        for attempt in range(max_retries):
            self._throttle()
            try:
                resp = self.session.get(url, timeout=self.timeout)
                self._last_request = time.monotonic()
                if resp.status_code == 200 and resp.text:
                    text = resp.text
                    if expect == "xml" and "akomantoso" not in text[:3000].lower():
                        raise NormattivaError(f"Risposta non-AKN da {url}")
                    if expect == "html" and _is_error_page(text):
                        raise NormattivaError(f"Pagina di errore da {url}")
                    return text
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise NormattivaError(f"HTTP {resp.status_code} da {url}")
                raise NormattivaError(f"HTTP {resp.status_code} da {url}")
            except (requests.RequestException, NormattivaError) as exc:
                last_exc = exc
                if attempt < max_retries - 1:
                    backoff = (2 ** attempt) + random.uniform(0.5, 1.5)
                    if urn:
                        self.warmup(urn, force=True)
                    time.sleep(backoff)
        err_detail = str(last_exc)
        raise NormattivaError(f"Errore connessione Normattiva ({err_detail})")

    def warmup(self, urn: str, force: bool = False) -> tuple[str, str]:
        if not force and self._warmed_urn == urn and hasattr(self, "_last_act_info") and self._last_act_info:
            return self._last_act_info
        self._warmed_urn = urn
        try:
            resp_text = self._get(f"{self.base_url}/uri-res/N2Ls?{urn}")
            cod_m = re.search(r"codiceRedazionale=([^\&\'\"]+)", resp_text)
            gu_m = re.search(r"dataPubblicazioneGazzetta=([^\&\'\"]+)", resp_text)
            cod = cod_m.group(1) if cod_m else ""
            gu = gu_m.group(1).split()[0] if gu_m else ""
            self._last_act_info = (cod, gu)
            return self._last_act_info
        except Exception:
            return ("", "")

    def get_tree(self, codice_redazionale: str, data_gazzetta: Union[date, str], urn: str) -> str:
        cod, dgu = self.warmup(urn)
        cod_redaz = codice_redazionale or cod
        dgu_str = (data_gazzetta.isoformat() if hasattr(data_gazzetta, "isoformat") else str(data_gazzetta)) if data_gazzetta else dgu
        
        if cod_redaz and dgu_str:
            url = (
                f"{self.base_url}/atto/caricaDettaglioAtto"
                f"?atto.dataPubblicazioneGazzetta={dgu_str}"
                f"&atto.codiceRedazionale={cod_redaz}&tipoDettaglio=multivigenza"
            )
        else:
            url = f"{self.base_url}/atto/caricaDettaglioAtto?tipoDettaglio=multivigenza"
        return self._get(url)

    def get_article_html(self, carica_params: str, urn: str) -> str:
        url = f"{self.base_url}/atto/caricaArticolo?{carica_params}"
        return self._get(url, urn=urn)

    def get_act_updates(self, codice_redazionale: str, data_gazzetta: Union[date, str], urn: str) -> str:
        cod, dgu = self.warmup(urn)
        cod_redaz = codice_redazionale or cod
        dgu_str = (data_gazzetta.isoformat() if hasattr(data_gazzetta, "isoformat") else str(data_gazzetta)) if data_gazzetta else dgu
        url = (
            f"{self.base_url}/do/atto/vediAggiornamentiAllAtto"
            f"?atto.dataPubblicazioneGazzetta={dgu_str}"
            f"&atto.codiceRedazionale={cod_redaz}"
        )
        return self._get(url, urn=urn)


"""Parser del testo di un articolo (HTML/AKN).
Copiato da civitas_engine per indipendenza del client.
"""

from __future__ import annotations
import re
from datetime import date
from typing import Optional
import warnings
from bs4 import BeautifulSoup
try:
    from bs4 import XMLParsedAsHTMLWarning
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
except ImportError:
    pass

from .enums import ProvisionType, RawFormat, ReferenceType
from .schema import LinkCandidate, ParsedVersion, ProvisionRef

_RUBRICA_RE = re.compile(r"\(([^)]{3,200})\)")

def _clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", (text or ""))).strip()

def _parse_it_date(value: str) -> Optional[date]:
    value = (value or "").strip()
    m = re.match(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", value)
    if m:
        d, mo, y = map(int, m.groups())
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    try:
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None

def parse_html(
    html: str, version_label: str = "orig.", version_order: int = 0
) -> ParsedVersion:
    soup = BeautifulSoup(html, "html.parser")
    body = (
        soup.find(id="testoNormalizzato") or
        soup.select_one("div.bodyTesto") or 
        soup.select_one("span.art-testo") or 
        soup.select_one("div.testo-articolo") or 
        soup.select_one("div.articolo") or 
        soup.select_one("span.attachment-just-text") or 
        soup.select_one("div.art_testo") or
        soup.select_one("div.texthtml") or
        soup
    )
    testo = _clean(body.get_text("\n", strip=True)) if body else ""
    lines = [ln for ln in testo.split("\n") if not any(nav in ln.lower() for nav in ["articolo successivo", "articolo precedente"])]
    testo = "\n".join(lines).strip()

    vig_start = vig_end = None
    vig_el = soup.select_one("div.vigore")
    if vig_el:
        vig_txt = vig_el.get_text(" ", strip=True)
        mstart = re.search(r"dal:?\s*(\d{1,2}[-/]\d{1,2}[-/]\d{4})", vig_txt)
        mend = re.search(r"\bal:?\s*(\d{1,2}[-/]\d{1,2}[-/]\d{4})", vig_txt)
        if mstart:
            vig_start = _parse_it_date(mstart.group(1))
        if mend:
            vig_end = _parse_it_date(mend.group(1))

    rubrica = None
    rm = _RUBRICA_RE.search(testo[:400])
    if rm:
        rubrica = rm.group(1).strip()

    return ParsedVersion(
        version_label=version_label,
        vigenza_start=vig_start,
        vigenza_end=vig_end,
        rubrica=rubrica,
        testo=testo
    )

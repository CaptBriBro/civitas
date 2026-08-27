"""Parser dell'albero multivigenza di Normattiva per civitas_client.
Copiato da civitas_engine per indipendenza del client.
"""

from __future__ import annotations
import re
from html import unescape
from typing import Optional
from bs4 import BeautifulSoup, Tag
from .schema import ArticleRef, UnitRef, VersionRef

_UNIT_RANK = {"parte": 0, "libro": 1, "titolo": 2, "capo": 3, "sezione": 4, "paragrafo": 5}
_UNIT_KEYWORDS = re.compile(
    r"^\s*(PARTE|LIBRO|TITOLO|CAPO|SEZIONE|Sezione|Paragrafo)\b", re.IGNORECASE
)
_VERSION_LABEL = re.compile(r"^\s*(orig\.?|agg\.?\s*\d+|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\s*$", re.IGNORECASE)
_CARICA_RE = re.compile(r"/atto/caricaArticolo\?[^'\"]*")
_ID_ARTICOLO_RE = re.compile(r"art\.idArticolo=(\d+)")
_ID_GRUPPO_RE = re.compile(r"art\.idGruppo=(\d+)")

def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()

def _extract_carica_params(anchor: Tag) -> Optional[str]:
    onclick = anchor.get("onclick", "") or ""
    href = anchor.get("href", "") or ""
    m = _CARICA_RE.search(unescape(onclick)) or _CARICA_RE.search(unescape(href))
    if not m:
        return None
    return m.group(0).split("/atto/caricaArticolo?", 1)[1].rstrip("&")

def _is_version_label(label: str) -> bool:
    return bool(_VERSION_LABEL.match(label.strip()))

def _version_order(label: str) -> int:
    lab = label.strip().lower()
    if lab.startswith("orig"):
        return 0
    m = re.search(r"agg\.?\s*(\d+)", lab)
    return int(m.group(1)) if m else 999

def _parse_header_units(header_html: str) -> list[tuple[str, str, Optional[str]]]:
    text = re.sub(r"<br\s*/?>", "\n", header_html, flags=re.IGNORECASE)
    text = re.sub(r"</(div|a|span|p)>", "\n", text, flags=re.IGNORECASE)
    lines = [_clean(unescape(re.sub(r"<[^>]+>", " ", ln))) for ln in text.split("\n")]
    lines = [ln for ln in lines if ln]
    units: list[tuple[str, str, Optional[str]]] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if _UNIT_KEYWORDS.match(ln):
            unit_type = ln.split()[0].lower()
            heading = None
            if i + 1 < len(lines) and not _UNIT_KEYWORDS.match(lines[i + 1]):
                heading = lines[i + 1]
                i += 1
            units.append((unit_type, ln, heading))
        i += 1
    return units

def parse_tree(html: str) -> tuple[list[UnitRef], list[ArticleRef]]:
    soup = BeautifulSoup(html, "html.parser")
    albero = soup.find(id="albero") or soup
    breadcrumb: dict[int, UnitRef] = {}
    units: list[UnitRef] = []
    articles: list[ArticleRef] = []
    ordering = 0
    current: Optional[ArticleRef] = None

    for el in albero.find_all(["div", "a"]):
        classes = el.get("class") or []
        if el.name == "div" and "collapse-div" in classes:
            for unit_type, label, heading in _parse_header_units(el.decode_contents()):
                rank = _UNIT_RANK.get(unit_type, 9)
                for r in list(breadcrumb):
                    if r >= rank:
                        breadcrumb.pop(r)
                path = tuple(breadcrumb[r].label for r in sorted(breadcrumb))
                uref = UnitRef(unit_type=unit_type, label=label, heading=heading,
                               ordering=len(units), path=path)
                breadcrumb[rank] = uref
                units.append(uref)
            continue

        if el.name == "a" and "numero_articolo" in classes:
            params = _extract_carica_params(el)
            if params is None:
                continue
            label = _clean(el.get_text())
            if not label:
                continue
            if _is_version_label(label) and current is not None:
                current.versions.append(VersionRef(
                    version_label=label.lower().replace(" ", ""),
                    version_order=_version_order(label),
                    carica_params=params,
                ))
                continue
            if not re.match(r"^art\.?\s*\d", label, re.IGNORECASE):
                continue
            ordering += 1
            numero = re.sub(r"^art\.?\s*", "", label, flags=re.IGNORECASE).strip()
            idm = _ID_ARTICOLO_RE.search(params)
            gm = _ID_GRUPPO_RE.search(params)
            path = tuple(breadcrumb[r].label for r in sorted(breadcrumb))
            current = ArticleRef(
                numero=numero, ordering=ordering,
                normattiva_article_id=idm.group(1) if idm else None,
                gruppo=gm.group(1) if gm else None,
                unit_path=path,
                versions=[VersionRef(version_label="orig.", version_order=0,
                                     carica_params=params, is_current=True)],
            )
            articles.append(current)

    _finalize_versions(articles)
    return units, articles

def _finalize_versions(articles: list[ArticleRef]) -> None:
    for art in articles:
        main_version = next((v for v in art.versions if v.is_current), None)
        historical = [v for v in art.versions if not v.is_current]
        if not historical:
            continue

        historical.sort(key=lambda v: v.version_order)
        
        if main_version:
            main_version.version_label = "vigente"
            main_version.version_order = 9999
            main_version.is_current = True
            for h in historical:
                h.is_current = False
            art.versions = historical + [main_version]
        else:
            historical[-1].is_current = True
            art.versions = historical

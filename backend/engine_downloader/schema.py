"""
DTO per i parser ed il downloader di Normattiva.
Copiati da civitas_engine per l'uso autonomo nel client.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from typing import Optional, List, Tuple
from .enums import ProvisionType, RawFormat, ReferenceType

@dataclass
class UnitRef:
    unit_type: str
    label: str
    heading: Optional[str] = None
    ordering: int = 0
    path: tuple[str, ...] = ()

@dataclass
class VersionRef:
    version_label: str
    version_order: int
    carica_params: str
    is_current: bool = False

@dataclass
class ArticleRef:
    numero: str
    ordering: int
    normattiva_article_id: Optional[str] = None
    gruppo: Optional[str] = None
    rubrica: Optional[str] = None
    unit_path: tuple[str, ...] = ()
    versions: list[VersionRef] = field(default_factory=list)

@dataclass
class ProvisionRef:
    provision_type: ProvisionType
    label: str
    ordering: int
    testo: str

@dataclass
class LinkCandidate:
    source_provision_ordering: int
    reference_type: ReferenceType
    target_raw_urn: str
    evidence_text: str

@dataclass
class ParsedVersion:
    version_label: str
    vigenza_start: Optional[date] = None
    vigenza_end: Optional[date] = None
    rubrica: Optional[str] = None
    testo: Optional[str] = None
    provisions: list[ProvisionRef] = field(default_factory=list)
    links: list[LinkCandidate] = field(default_factory=list)

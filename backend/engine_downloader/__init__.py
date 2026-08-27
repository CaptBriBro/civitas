"""
Sotto-modulo di acquisizione normativi da Normattiva per Civitas Client.
Copiato e adattato dai servizi di civitas_engine per l'esecuzione autonoma lato client.
"""

from .normattiva_client import NormattivaClient, NormattivaError
from .tree_parser import parse_tree
from .article_parser import parse_html
from .act_updates_parser import ActUpdateEntry, parse_act_updates_html
from .schema import ArticleRef, UnitRef, VersionRef, ParsedVersion
from .enums import RawFormat, ProvisionType, ArticleStatus

__all__ = [
    "NormattivaClient",
    "NormattivaError",
    "parse_tree",
    "parse_html",
    "ActUpdateEntry",
    "parse_act_updates_html",
    "ArticleRef",
    "UnitRef",
    "VersionRef",
    "ParsedVersion",
    "RawFormat",
    "ProvisionType",
    "ArticleStatus"
]

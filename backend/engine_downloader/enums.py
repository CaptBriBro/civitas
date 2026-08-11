"""
Enum usati dai parser e downloader di Normattiva.
Copiati da civitas_engine per indipendenza del client.
"""

from enum import Enum, auto

class RawFormat(str, Enum):
    HTML = "HTML"
    AKN_XML = "AKN_XML"
    TXT = "TXT"

class ProvisionType(str, Enum):
    ARTICLE = "ARTICLE"
    PARAGRAPH = "PARAGRAPH"
    SUBPARAGRAPH = "SUBPARAGRAPH"
    LETTER = "LETTER"
    NUMBER = "NUMBER"

class ReferenceType(str, Enum):
    INTERNAL = "INTERNAL"
    EXTERNAL = "EXTERNAL"

class ArticleStatus(str, Enum):
    VIGENTE = "VIGENTE"
    IN_FORCE = "IN_FORCE"
    REPEALED = "REPEALED"
    MODIFIED = "MODIFIED"

"""Parser per la tabella degli aggiornamenti all'atto di Normattiva."""
import re
from typing import Dict, List, Any, Optional
from bs4 import BeautifulSoup
from pydantic import BaseModel

class ActUpdateEntry(BaseModel):
    progr: Optional[str] = None
    data_pubblicazione: Optional[str] = None
    atto_modificante: Optional[str] = None
    testo_disposizione: str
    target_articles_detected: List[str] = []

def parse_act_updates_html(html: str) -> List[ActUpdateEntry]:
    """Estrae l'elenco strutturato delle novelle e aggiornamenti all'atto."""
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    if not tables:
        return []

    table = tables[0]
    rows = table.find_all("tr")
    
    entries: List[ActUpdateEntry] = []
    current_progr: Optional[str] = None
    current_date: Optional[str] = None
    current_act: Optional[str] = None

    art_regex = re.compile(r"\b(?:art(?:icolo)?\.?|articoli)\s*(\d+[a-z\-]*(?:\s*(?:,|e|al)\s*\d+[a-z\-]*)*)", re.IGNORECASE)

    for row in rows:
        cells = [td.get_text(separator=" ", strip=True) for td in row.find_all("td")]
        if not cells or len(cells) < 3:
            continue

        progr_raw, date_raw, content_raw = cells[0], cells[1], cells[2]
        
        if progr_raw:
            current_progr = progr_raw
        if date_raw:
            current_date = date_raw

        # Se il testo contiene il nome dell'atto in intestazione (es. REGIO DECRETO... o LEGGE...)
        # spesso separato da newline o prima parte del testo
        lines = [l.strip() for l in content_raw.split("\n") if l.strip()]
        if not lines:
            continue

        first_line = lines[0]
        # Se la riga sembra l'indicazione dell'atto
        if any(keyword in first_line.upper() for keyword in ["LEGGE", "DECRETO", "D.L.", "D.LGS", "R.D.", "D.P.R."]) and len(first_line) < 180:
            current_act = first_line
            disposition_text = "\n".join(lines[1:]) if len(lines) > 1 else first_line
        else:
            disposition_text = content_raw

        # Rileva eventuali menzioni di articoli (es. art. 1, art. 91)
        detected_articles = []
        for match in art_regex.finditer(disposition_text):
            detected_articles.append(match.group(0))

        entries.append(
            ActUpdateEntry(
                progr=current_progr,
                data_pubblicazione=current_date,
                atto_modificante=current_act,
                testo_disposizione=disposition_text.strip(),
                target_articles_detected=list(set(detected_articles)),
            )
        )

    return entries

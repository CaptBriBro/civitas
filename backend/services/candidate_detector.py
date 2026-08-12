"""
Service per la Candidate Detection deterministica dei rinvii normativi e delle relazioni giuridiche.
Analizza il testo di ciascuna disposizione per calcolare il punteggio di probabilità (candidate_score)
e isolare i segmenti candidati prima del passaggio ad LLM Ollama o della generazione di un TaskProposal.
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Tuple

# Pattern ad alta confidenza per candidate detection
CANDIDATE_PATTERNS: List[Tuple[str, float, str]] = [
    (r"\bABROGA(?:TO|TI|TA|TE|ZION[IE])\b", 1.0, "Abrogazione"),
    (r"\bSOSTITUIT[OATI]\b|\bSOSTITUZIONE\b", 0.95, "Sostituzione"),
    (r"\bIN DEROGA\b", 0.95, "Deroga"),
    (r"\bSALVO QUANTO (?:DISPOSTO|PREVISTO)\b|\bFATTO SALVO\b|\bFATTA SALVA\b", 0.90, "Eccezione / Fatto Salvo"),
    (r"\bPER QUANTO NON PREVISTO\b", 0.90, "Applicazione Residuale"),
    (r"\bSI APPLICA(?:NO)?\b|\bTROVA(?:NO)? APPLICAZIONE\b", 0.85, "Applicazione"),
    (r"\bIN QUANTO COMPATIBIL[IE]\b", 0.85, "Compatibilità"),
    (r"\bFERMO RESTANDO\b|\bRESTA FERMO\b", 0.85, "Fermo Restando"),
    (r"\bNON SI APPLICA(?:NO)?\b", 0.85, "Esclusione"),
    (r"\bAI SENSI DEL(?:L')?\b|\bA NORMA DEL(?:L')?\b|\bDI CUI AL(?:L')?\b|\bPREVISTO DAL(?:L')?\b", 0.75, "Riferimento Generico"),
    (r"\bNEI LIMITI PREVISTI\b|\bALLE CONDIZIONI PREVISTE\b", 0.80, "Condizione / Limite"),
    (r"\b(?:LEGGE|L\.|D\.LGS\.|DECRETO LEGISLATIVO|D\.P\.R\.|DECRETO-LEGGE|D\.L\.|R\.D\.|REGIO DECRETO)\s+\d+", 0.85, "Citazione Atto Esterno"),
    (r"\bARTICOL[OI]\s+\d+", 0.70, "Menzione Articolo"),
]

# Pattern da escludere (falsi positivi come "salvo che il fatto...")
FALSE_POSITIVE_EXCLUSIONS = [
    re.compile(r"salvo che il fatto", re.IGNORECASE),
    re.compile(r"salvo che il debitore", re.IGNORECASE),
    re.compile(r"salvo che sia diversamente", re.IGNORECASE),
]

def analyze_article_candidate(text: str) -> Dict[str, Any]:
    """
    Scansiona il testo dell'articolo e restituisce:
    - candidate_score: float (da 0.0 a 1.0)
    - has_candidates: bool
    - matched_keywords: List[str]
    - matched_snippets: List[str]
    """
    if not text or not text.strip():
        return {
            "candidate_score": 0.0,
            "has_candidates": False,
            "matched_keywords": [],
            "matched_snippets": [],
            "recommended_action": "NO_RELATIONS"
        }

    max_score = 0.0
    matched_keywords: List[str] = []
    matched_snippets: List[str] = []

    for pattern_str, score, label in CANDIDATE_PATTERNS:
        matches = list(re.finditer(pattern_str, text, re.IGNORECASE))
        if matches:
            # Controllo falsi positivi
            valid_matches = []
            for m in matches:
                snippet = text[max(0, m.start() - 20):min(len(text), m.end() + 30)].strip()
                if any(fp.search(snippet) for fp in FALSE_POSITIVE_EXCLUSIONS):
                    continue
                valid_matches.append((m, snippet))

            if valid_matches:
                if score > max_score:
                    max_score = score
                if label not in matched_keywords:
                    matched_keywords.append(label)
                for _, snip in valid_matches[:2]:
                    if snip not in matched_snippets:
                        matched_snippets.append(snip)

    has_candidates = max_score >= 0.5
    
    # Recommendation text
    if max_score >= 0.85:
        recommendation = "HIGH_PROBABILITY"
    elif max_score >= 0.60:
        recommendation = "MEDIUM_PROBABILITY"
    elif max_score >= 0.40:
        recommendation = "LOW_PROBABILITY"
    else:
        recommendation = "NO_RELATIONS"

    return {
        "candidate_score": round(max_score, 2),
        "has_candidates": has_candidates,
        "matched_keywords": matched_keywords,
        "matched_snippets": matched_snippets,
        "recommended_action": recommendation
    }

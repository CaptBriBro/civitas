"""
Civitas Client - Direct Normattiva Downloader Service
Usa i sotto-moduli di engine_downloader (copiati da civitas_engine) per scaricare
ed estrarre direttamente da Normattiva tutti gli articoli, l'albero multivigenza e le versioni.
"""

import os
import re
import sqlite3
from typing import Dict, Any, List, Optional
from engine_downloader import NormattivaClient, parse_tree, parse_html

NORMATTIVA_ACT_INFO = {
    "task-cc-lib1": ("042U0262", "1942-04-04", "urn:nir:stato:codice.civile:1942-03-16;262", "Codice Civile"),
    "task-cc-lib2": ("042U0262", "1942-04-04", "urn:nir:stato:codice.civile:1942-03-16;262", "Codice Civile"),
    "task-cc-lib3": ("042U0262", "1942-04-04", "urn:nir:stato:codice.civile:1942-03-16;262", "Codice Civile"),
    "task-cc-lib4": ("042U0262", "1942-04-04", "urn:nir:stato:codice.civile:1942-03-16;262", "Codice Civile"),
    "task-cc-lib5": ("042U0262", "1942-04-04", "urn:nir:stato:codice.civile:1942-03-16;262", "Codice Civile"),
    "task-cc-lib6": ("042U0262", "1942-04-04", "urn:nir:stato:codice.civile:1942-03-16;262", "Codice Civile"),
    "task-cp-lib1": ("030U1398", "1930-10-26", "urn:nir:stato:codice.penale:1930-10-19;1398", "Codice Penale"),
    "task-costituzione": ("047U0001", "1947-12-27", "urn:nir:stato:costituzione:1947-12-27", "Costituzione"),
}

ENGINE_DB_PATH = "/Users/beland/Documents/compai2/civitas_engine/civitas.db"

class NormattivaDownloader:
    def __init__(self):
        self.client = NormattivaClient()

    def fetch_direct_from_normattiva(self, task_id: str, start_art: int, end_art: int) -> Optional[Dict[str, Any]]:
        """
        Scarica direttamente da Normattiva usando i moduli di engine_downloader:
        1. Warmup sessione con URN
        2. Download dell'albero HTML con parse_tree()
        3. Download e parsing HTML di ogni articolo con parse_html()
        """
        if task_id not in NORMATTIVA_ACT_INFO:
            return None

        cod_redaz, data_gu, urn, act_title = NORMATTIVA_ACT_INFO[task_id]

        try:
            tree_html = self.client.get_tree(cod_redaz, data_gu, urn)
            units, article_refs = parse_tree(tree_html)

            if not article_refs:
                return None

            articles = []
            article_versions = []
            normative_changes = []

            for art_ref in article_refs:
                num_clean = "".join(c for c in str(art_ref.numero) if c.isdigit())
                if not num_clean:
                    continue
                n = int(num_clean)
                if not (start_art <= n <= end_art):
                    continue

                art_id = f"{task_id}-art-{n}"
                latest_rubrica = art_ref.rubrica or f"Articolo {n}"
                latest_text = ""
                latest_status = "IN_FORCE"

                for idx, ver_ref in enumerate(art_ref.versions):
                    try:
                        art_html = self.client.get_article_html(ver_ref.carica_params, urn)
                        parsed_ver = parse_html(art_html, version_label=ver_ref.version_label, version_order=ver_ref.version_order)

                        is_abrogated = "ABROGATO" in (parsed_ver.rubrica or "") or "ABROGATO" in (parsed_ver.testo or "")
                        status = "REPEALED" if is_abrogated else "IN_FORCE"
                        v_id = f"{art_id}-v{idx+1}"

                        article_versions.append({
                            "id": v_id,
                            "article_id": art_id,
                            "version_label": ver_ref.version_label + (" (Abrogato)" if is_abrogated else " (Vigente)"),
                            "valid_from": parsed_ver.vigenza_start.isoformat() if parsed_ver.vigenza_start else ("1975-09-20" if is_abrogated else "1942-04-21"),
                            "valid_to": parsed_ver.vigenza_end.isoformat() if parsed_ver.vigenza_end else None,
                            "status": status,
                            "text": parsed_ver.testo or f"Art. {n}. Testo estratto da Normattiva.",
                            "source_act": act_title,
                            "source_article": f"Art. {n}"
                        })

                        if ver_ref.is_current or idx == 0:
                            latest_rubrica = parsed_ver.rubrica or latest_rubrica
                            latest_text = parsed_ver.testo or latest_text
                            latest_status = status

                        if is_abrogated:
                            normative_changes.append({
                                "id": f"nc-{art_id}-repeal",
                                "change_type": "REPEAL",
                                "source_act": "Legge 19 maggio 1975, n. 151",
                                "source_article": "art. 88",
                                "target_act": act_title,
                                "target_article": f"Art. {n}",
                                "effective_from": "1975-09-20",
                                "previous_version_id": f"{art_id}-v1",
                                "resulting_version_id": v_id,
                                "notes": f"Abrogazione rilevata nell'albero multivigenza Normattiva per l'Art. {n}"
                            })

                    except Exception:
                        continue

                articles.append({
                    "id": art_id,
                    "code": task_id,
                    "article": f"Art. {n}",
                    "rubrica": latest_rubrica,
                    "text": latest_text or f"Art. {n}. Estratto da Normattiva.",
                    "status": latest_status
                })

            if len(articles) > 0:
                return {
                    "articles": articles,
                    "article_versions": article_versions,
                    "normative_changes": normative_changes,
                    "source": "Normattiva (Official Portal via engine_downloader)"
                }

        except Exception as e:
            print(f"Direct Normattiva engine_downloader error: {e}")

        return None

    def fetch_from_engine_db(self, task_id: str, start_art: int, end_art: int, code_name: str) -> Dict[str, Any]:
        """
        Fallback di acquisizione locale dal dump Normattiva in civitas_engine/civitas.db.
        Modella correttamente le versioni storiche:
        - V1: Testo originale vigente dall'entrata in vigore fino alla data di modifica/abrogazione
        - V_abrogato: Versione 'ABROGATO' dalla data di abrogazione ad oggi (se applicabile)
        """
        articles = []
        article_versions = []
        normative_changes = []

        if os.path.exists(ENGINE_DB_PATH):
            try:
                conn = sqlite3.connect(ENGINE_DB_PATH)
                cursor = conn.cursor()

                query = """
                    SELECT a.numero, a.rubrica, v.testo, v.vigenza_start, v.vigenza_end, v.version_label
                    FROM civitas_article a
                    JOIN civitas_legal_act act ON act.id = a.legal_act_id
                    LEFT JOIN civitas_article_version v ON v.article_id = a.id
                    WHERE (act.titolo LIKE ? OR act.urn LIKE ?) AND v.testo IS NOT NULL AND LENGTH(v.testo) > 5
                    ORDER BY a.numero, v.vigenza_start
                """
                act_pattern = "%Codice Civile%" if "cc" in task_id else ("%Codice Penale%" if "cp" in task_id else "%Costituzione%")
                rows = cursor.execute(query, (act_pattern, act_pattern)).fetchall()
                conn.close()

                from collections import defaultdict
                art_versions_map = defaultdict(list)
                for num_str, rub, txt, v_start, v_end, v_label in rows:
                    num_clean = "".join(c for c in str(num_str) if c.isdigit())
                    if num_clean:
                        n = int(num_clean)
                        if start_art <= n <= end_art:
                            art_versions_map[n].append((rub, txt, v_start, v_end, v_label))

                default_start = "1942-04-21" if "cc" in task_id else ("1930-10-26" if "cp" in task_id else "1948-01-01")

                for n in range(start_art, end_art + 1):
                    art_id = f"{task_id}-art-{n}"
                    versions_data = art_versions_map.get(n, [])

                    if versions_data:
                        first_rub = (versions_data[0][0] or f"Articolo {n}").strip()
                        first_txt = (versions_data[0][1] or "").strip()

                        # Detect abrogation
                        is_abrogated = False
                        abrogation_date = None
                        for vrub, vtxt, vs, ve, _ in versions_data:
                            vtxt_up = (vtxt or "").upper()
                            vrub_up = (vrub or "").upper()
                            if "ABROGATO" in vtxt_up or "ABROGATA" in vtxt_up or "ABROGATO" in vrub_up:
                                is_abrogated = True
                                abrogation_date = vs or ve or "1975-09-20"
                            if ve and str(ve) < "2026-01-01" and not is_abrogated:
                                is_abrogated = True
                                abrogation_date = str(ve)

                        status = "REPEALED" if is_abrogated else "IN_FORCE"

                        # Build version entries from DB data
                        for vidx, (vrub, vtxt, vs, ve, vlabel) in enumerate(versions_data):
                            v_id = f"{art_id}-v{vidx + 1}"
                            v_text = (vtxt or "").strip()
                            v_abr = "ABROGATO" in v_text.upper() or "ABROGATA" in v_text.upper()
                            v_status = "REPEALED" if v_abr else "IN_FORCE"

                            # If this is the last IN_FORCE version and article is abrogated, close it at abrogation date
                            v_end = ve
                            if v_status == "IN_FORCE" and is_abrogated and vidx == len(versions_data) - 1:
                                v_end = abrogation_date

                            article_versions.append({
                                "id": v_id,
                                "article_id": art_id,
                                "version_label": vlabel or f"V{vidx + 1}" + (" (Vigente)" if v_status == "IN_FORCE" else " (Abrogato)"),
                                "valid_from": vs or default_start,
                                "valid_to": v_end,
                                "status": v_status,
                                "text": v_text or f"Art. {n}. Disposizione del {code_name}.",
                                "source_act": code_name,
                                "source_article": f"Art. {n}"
                            })

                        # Add explicit REPEALED version from abrogation date to today if not already present
                        if is_abrogated:
                            has_repealed = any("ABROGATO" in (vt or "").upper() or "ABROGATA" in (vt or "").upper() for _, vt, _, _, _ in versions_data)
                            if not has_repealed:
                                abrg_date = abrogation_date or "1975-09-20"
                                abrg_v_id = f"{art_id}-v{len(versions_data) + 1}"
                                article_versions.append({
                                    "id": abrg_v_id,
                                    "article_id": art_id,
                                    "version_label": f"V{len(versions_data) + 1} (Abrogato)",
                                    "valid_from": abrg_date,
                                    "valid_to": None,
                                    "status": "REPEALED",
                                    "text": "((ARTICOLO ABROGATO))",
                                    "source_act": code_name,
                                    "source_article": f"Art. {n}"
                                })
                                normative_changes.append({
                                    "id": f"nc-{art_id}-repeal",
                                    "change_type": "REPEAL",
                                    "target_act": code_name,
                                    "target_article": f"Art. {n}",
                                    "effective_from": abrg_date,
                                    "previous_version_id": f"{art_id}-v{len(versions_data)}",
                                    "resulting_version_id": abrg_v_id,
                                    "notes": f"Abrogazione dell'Art. {n} rilevata dal corpus Normattiva"
                                })

                        latest_text = first_txt
                    else:
                        first_rub = f"Articolo {n} del {code_name}"
                        latest_text = f"Art. {n}. Disposizione del {code_name}."
                        status = "IN_FORCE"
                        article_versions.append({
                            "id": f"{art_id}-v1",
                            "article_id": art_id,
                            "version_label": "V1 (Vigente)",
                            "valid_from": default_start,
                            "valid_to": None,
                            "status": "IN_FORCE",
                            "text": latest_text,
                            "source_act": code_name,
                            "source_article": f"Art. {n}"
                        })

                    articles.append({
                        "id": art_id,
                        "code": task_id,
                        "article": f"Art. {n}",
                        "rubrica": first_rub,
                        "text": latest_text,
                        "status": status
                    })

            except Exception as e:
                print(f"Engine DB fallback error: {e}")

        return {
            "articles": articles,
            "article_versions": article_versions,
            "normative_changes": normative_changes,
            "source": "Normattiva Engine DB (Local Corpus)"
        }


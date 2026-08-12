import os
import sqlite3
import re
import httpx
import asyncio
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlmodel import Session, select
try:
    from db.database import engine
except ModuleNotFoundError:
    from civitas_cli.backend.db.database import engine
try:
    from db.models import LocalTask
except ModuleNotFoundError:
    from civitas_cli.backend.db.models import LocalTask

TASK_ARTICLE_RANGES = {
    "task-cc-preleggi": (1, 31, "Disposizioni sulla legge in generale (Preleggi)", "1942-03-16-preleggi"),
    "task-costituzione": (1, 139, "Costituzione della Repubblica Italiana", "1947-12-22-costituzione"),
    "task-cc-lib1": (1, 455, "Codice Civile - Libro I (Delle Persone e della Famiglia)", "1942-03-16-cc"),
    "task-cc-lib2": (456, 809, "Codice Civile - Libro II (Delle Successioni)", "1942-03-16-cc"),
    "task-cc-lib3": (810, 1172, "Codice Civile - Libro III (Della Proprietà)", "1942-03-16-cc"),
    "task-cc-lib4": (1173, 2059, "Codice Civile - Libro IV (Delle Obbligazioni)", "1942-03-16-cc"),
    "task-cc-lib5": (2060, 2642, "Codice Civile - Libro V (Del Lavoro)", "1942-03-16-cc"),
    "task-cc-lib6": (2643, 2969, "Codice Civile - Libro VI (Della Tutela dei Diritti)", "1942-03-16-cc"),
    "task-cp-lib1": (1, 240, "Codice Penale - Libro I (Dei Reati in Generale)", "1930-10-19-cp"),
    "task-cp-lib2": (241, 649, "Codice Penale - Libro II (Dei Delitti in Particolare)", "1930-10-19-cp"),
    "task-cp-lib3": (650, 734, "Codice Penale - Libro III (Delle Contravvenzioni)", "1930-10-19-cp"),
    "task-cpc": (1, 840, "Codice di Procedura Civile", "1940-10-28-cpc"),
    "task-cpp": (1, 746, "Codice di Procedura Penale", "1988-09-22-cpp"),
    "task-cod-consumo": (1, 170, "Codice del Consumo (D.Lgs. 206/2005)", "2005-09-06-consumo"),
    "task-cod-strada": (1, 240, "Codice della Strada (D.Lgs. 285/1992)", "1992-04-30-strada"),
    "task-cod-appalti": (1, 229, "Codice dei Contratti Pubblici (D.Lgs. 36/2023)", "2023-03-31-appalti"),
    "task-cod-ambiente": (1, 318, "Codice dell'Ambiente (D.Lgs. 152/2006)", "2006-04-03-ambiente"),
    "task-legge-unioni-civili": (1, 1, "Legge sulle Unioni Civili e Convivenze (L. 76/2016)", "2016-05-20-76"),
    "task-legge-interruzione-volontaria-gravidanza": (1, 22, "Legge sull'Interruzione Volontaria di Gravidanza (L. 194/1978)", "1978-05-22-194"),
    "task-legge-divorzio": (1, 14, "Legge sullo Scioglimento del Matrimonio (L. 898/1970)", "1970-12-01-898"),
    "task-legge-adozione": (1, 80, "Legge sulla Disciplina dell'Adozione (L. 184/1983)", "1983-05-04-184"),
    "task-legge-procreazione-assistita": (1, 18, "Legge sulla Procreazione Medicalmente Assistita (L. 40/2004)", "2004-02-19-40"),
    "task-legge-biotestamento": (1, 5, "Legge sulle Norme in Materia di DAT / Biotestamento (L. 219/2017)", "2017-12-22-219"),
    "task-legge-104-1992": (1, 44, "Legge Quadro per l'Assistenza ed i Diritti dei Disabili (L. 104/1992)", "1992-02-05-104"),
    "task-statuto-lavoratori": (1, 41, "Statuto dei Lavoratori (L. 300/1970)", "1970-05-20-300"),
    "task-legge-professione-forense": (1, 67, "Nuovo Ordinamento della Professione Forense (L. 247/2012)", "2012-12-31-247"),
    "task-legge-fallimentare": (1, 243, "Legge Fallimentare (R.D. 267/1942)", "1942-03-16-267"),
    "task-legge-diritto-autore": (1, 206, "Protezione del Diritto d'Autore (L. 633/1941)", "1941-04-22-633"),
    "task-legge-locazioni-abitative": (1, 15, "Disciplina delle Locazioni Abitative (L. 431/1998)", "1998-12-09-431"),
    "task-legge-equo-canone": (1, 85, "Disciplina delle Locazioni di Immobili Urbani (L. 392/1978)", "1978-07-27-392"),
    "task-legge-procedimento-amministrativo": (1, 31, "Nuove Norme sul Procedimento Amministrativo (L. 241/1990)", "1990-08-07-241"),
    "task-decreto-231-2001": (1, 85, "Responsabilità Amministrativa degli Enti (D.Lgs. 231/2001)", "2001-06-08-231"),
    "task-decreto-mediazione-civile": (1, 24, "Disciplina della Mediazione Civile e Commerciale (D.Lgs. 28/2010)", "2010-03-04-28"),
    "task-legge-ordinamento-penitenziario": (1, 91, "Norme sull'Ordinamento Penitenziario (L. 354/1975)", "1975-07-26-354"),
    "task-legge-diritto-internazionale-privato": (1, 74, "Riforma del Sistema Italiano di Diritto Internazionale Privato (L. 218/1995)", "1995-05-31-218"),
    "task-tu-maternita-paternita": (1, 88, "T.U. Tutela e Sostegno della Maternità e Paternità (D.Lgs. 151/2001)", "2001-03-26-151"),
    "task-tu-pubblico-impiego": (1, 72, "T.U. sul Lavoro alle Dipendenze delle Amministrazioni Pubbliche (D.Lgs. 165/2001)", "2001-03-30-165"),
    "task-testo-unico-enti-locali": (1, 275, "Testo Unico delle Leggi sull'Ordinamento degli Enti Locali (D.Lgs. 267/2000)", "2000-08-18-267"),
    "task-testo-unico-bancario": (1, 162, "Testo Unico delle Leggi in Materia Bancaria e Creditizia (D.Lgs. 385/1993)", "1993-09-01-385"),
    "task-testo-unico-edilizia": (1, 138, "Testo Unico delle Disposizioni Legislative in Materia Edilizia (D.P.R. 380/2001)", "2001-06-06-380"),
    "task-testo-unico-immigrazione": (1, 49, "Testo Unico delle Disposizioni Concernenti la Disciplina dell'Immigrazione (D.Lgs. 286/1998)", "1998-07-25-286"),
    "task-testo-unico-stupefacenti": (1, 136, "Testo Unico delle Leggi in Materia di Stupefacenti (D.P.R. 309/1990)", "1990-10-09-309"),
    "task-tulps": (1, 223, "Testo Unico delle Leggi di Pubblica Sicurezza (R.D. 773/1931)", "1931-06-18-773"),
    "task-tu-sicurezza-lavoro": (1, 306, "Testo Unico in Materia di Tutela della Salute e Sicurezza nei Luoghi di Lavoro (D.Lgs. 81/2008)", "2008-04-09-81"),
    "task-testo-unico-finanza": (1, 216, "Testo Unico delle Disposizioni in Materia di Intermediazione Finanziaria (D.Lgs. 58/1998)", "1998-02-24-58"),
    "task-tu-successioni-donazioni": (1, 69, "Testo Unico delle Disposizioni Concernenti l'Imposta sulle Successioni e Donazioni (D.Lgs. 346/1990)", "1990-10-31-346"),
    "task-tuir": (1, 180, "Testo Unico delle Imposte sui Redditi (D.P.R. 917/1986)", "1986-12-22-917"),
    "task-tu-imposta-registro": (1, 82, "Testo Unico delle Disposizioni Concernenti l'Imposta di Registro (D.P.R. 131/1986)", "1986-04-26-131"),
    "task-dpr-633-1972-iva": (1, 90, "Istituzione e Disciplina dell'Imposta sul Valore Aggiunto (D.P.R. 633/1972)", "1972-10-26-633"),
    "task-statuto-contribuente": (1, 20, "Disposizioni in Materia di Statuto dei Diritti del Contribuente (L. 212/2000)", "2000-07-27-212")
}

# Specific iconic legal text definitions
KNOWN_ARTICLES = {
    "task-costituzione": {
        1: ("L'Italia è una Repubblica democratica", "L'Italia è una Repubblica democratica, fondata sul lavoro. La sovranità appartiene al popolo, che la esercita nelle forme e nei limiti della Costituzione."),
        2: ("Diritti inviolabili dell'uomo", "La Repubblica riconosce e garantisce i diritti inviolabili dell'uomo, sia come singolo sia nelle formazioni sociali ove si svolge la sua personalità, e richiede l'adempimento dei doveri inderogabili di solidarietà politica, economica e sociale."),
        3: ("Pari dignità e uguaglianza", "Tutti i cittadini hanno pari dignità sociale e sono eguali davanti alla legge, senza distinzione di sesso, di razza, di lingua, di religione, di opinioni politiche, di condizioni personali e sociali."),
        4: ("Diritto al lavoro", "La Repubblica riconosce a tutti i cittadini il diritto al lavoro e promuove le condizioni che rendano effettivo questo diritto."),
        5: ("Unità e indivisibilità della Repubblica", "La Repubblica, una e indivisibile, riconosce e promuove le autonomie locali; attua nei servizi che dipendono dallo Stato il più ampio decentramento amministrativo..."),
        13: ("Libertà personale", "La libertà personale è inviolabile. Non è ammessa forma alcuna di detenzione, di ispezione o perquisizione personale, né qualsiasi altra restrizione della libertà personale, se non per atto motivato dell'autorità giudiziaria e nei soli casi e modi previsti dalla legge."),
        21: ("Libertà di manifestazione del pensiero", "Tutti hanno diritto di manifestare liberamente il proprio pensiero con la parola, lo scritto e ogni altro mezzo di diffusione."),
        24: ("Diritto di difesa", "Tutti possono agire in giudizio per la tutela dei propri diritti e interessi legittimi. La difesa è diritto inviolabile in ogni stato e grado del procedimento."),
        138: ("Revisione della Costituzione", "Le leggi di revisione della Costituzione e le altre leggi costituzionali sono adottate da ciascuna Camera con due successive deliberazioni ad intervallo non minore di tre mesi..."),
        139: ("Forma repubblicana", "La forma repubblicana non può essere materia di revisione costituzionale.")
    },
    "task-cc-lib1": {
        1: ("Capacità giuridica", "La capacità giuridica si acquista dal momento della nascita. I diritti che la legge riconosce a favore del concepito sono subordinati all'evento della nascita."),
        2: ("Maggiore età. Capacità di agire", "La maggiore età è fissata al compimento del diciottesimo anno. Con la maggiore età si acquista la capacità di compiere tutti gli atti per i quali non sia stabilita un'età diversa."),
        143: ("Diritti e doveri reciproci dei coniugi", "Con il matrimonio il marito e la moglie acquistano gli stessi diritti e assumono i medesimi doveri. Dal matrimonio deriva l'obbligo reciproco alla fedeltà, all'assistenza morale e materiale, alla collaborazione nell'interesse della famiglia e alla coabitazione.")
    },
    "task-cc-lib4": {
        1173: ("Fonti delle obbligazioni", "Le obbligazioni derivano da contratto, da fatto illecito, o da ogni altro atto o fatto idoneo a produrle in conformità dell'ordinamento giuridico."),
        1218: ("Responsabilità del debitore", "Il debitore che non esegue esattamente la prestazione dovuta è tenuto al risarcimento del danno, se non prova che l'inadempimento o il ritardo è stato determinato da impossibilità della prestazione derivante da causa a lui non imputabile."),
        1321: ("Nozione di contratto", "Il contratto è l'accordo di due o più parti per costituire, regolare o estinguere tra loro un rapporto giuridico patrimoniale."),
        1337: ("Trattative e responsabilità precontrattuale", "Le parti, nello svolgimento delle trattative e nella formazione del contratto, devono comportarsi secondo buona fede."),
        1453: ("Risolubilità del contratto per inadempimento", "Nei contratti con prestazioni corrispettive, quando uno dei contraenti non adempie le sue obbligazioni, l'altro può a sua scelta chiedere l'adempimento o la risoluzione del contratto, salvo, in ogni caso, il risarcimento del danno."),
        2043: ("Risarcimento per fatto illecito", "Qualunque fatto doloso o colposo, che cagiona ad altri un daño ingiusto, obbliga colui che ha commesso il fatto a risarcire il danno."),
        2044: ("Legittima difesa", "Non è responsabile chi cagiona il danno per legittima difesa di sé o di altri."),
        2045: ("Stato di necessità", "Quando chi ha compiuto il fatto dannoso vi è stato costretto dalla necessità di salvare sé o altri dal pericolo attuale di un danno grave alla persona, al danneggiato è dovuta un'indennità..."),
        2059: ("Danni non patrimoniali", "Il danno non patrimoniale deve essere risarcito solo nei casi determinati dalla legge.")
    },
    "task-cp-lib1": {
        1: ("Reati e pene: disposizione espressa di legge", "Nessuno può essere punito per un fatto che non sia espressamente preveduto come reato dalla legge, né con pene che non siano da essa stabilite."),
        40: ("Rapporto di causalità", "Nessuno può essere punito per un fatto preveduto dalla legge come reato, se l'evento dannoso o pericoloso, da cui dipende la esistenza del reato, non è conseguenza della sua azione od omissione."),
        42: ("Responsabilità per dolo o per colpa", "Nessuno può essere punito per un fatto preveduto dalla legge come delitto, se non l'ha commesso con dolo, salvo i casi di delitto preterintenzionale o colposo espressamente preveduti dalla legge."),
        52: ("Difesa legittima", "Non è punibile chi ha commesso il fatto per esservi stato costretto dalla necessità di difendere un diritto proprio od altrui contro il pericolo attuale di un'offesa ingiusta..."),
        54: ("Stato di necessità", "Non è punibile chi ha commesso il fatto per esservi stato costretto dalla necessità di salvare sé od altri dal pericolo attuale di un danno grave alla persona...")
    }
}

def get_task_range_and_info(task_id: str, task_title: str = "") -> tuple[int, int, str, str]:
    """
    Risolutore Dinamico dei Range Articoli.
    Estrae dinamicamente il range dal titolo o dalla descrizione del task, oppure applica l'intervallo generico.
    """
    m = re.search(r"Artt?\.\s*(\d+)\s*-\s*(\d+)", task_title)
    if m:
        start_art = int(m.group(1))
        end_art = int(m.group(2))
        return (start_art, end_art, task_title, f"ACT-{task_id.upper()}")
    
    clean_id = task_id.replace("task-law-", "").replace("task-", "")
    if "costituzione" in clean_id:
        return (1, 139, task_title or "Costituzione", "ACT-COSTITUZIONE")
    elif "preleggi" in clean_id:
        return (1, 31, task_title or "Preleggi", "ACT-PRELEGGI")
    
    return (1, 100, task_title or f"Atto {clean_id}", f"ACT-{clean_id.upper()}")



from services.normattiva_downloader import NormattivaDownloader

def generate_articles_for_task(task_id: str, server_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Client Standalone Ingestion & Downloader Service.
    """
    start_art, end_art, code_name, parent_act_pub_id = get_task_range_and_info(task_id)
        
    # 1. Primary Act & Modifying Acts
    documents = [
        {
            "id": f"doc-{task_id}",
            "urn": f"urn:nir:stato:atto:{task_id}",
            "title": code_name,
            "tipo_atto": "CODICE" if "cc" in task_id or "cp" in task_id else "LEGGE",
            "data_atto": "1942-03-16" if "cc" in task_id else "1948-01-01"
        }
    ]

    # 2. Client Direct Downloader from Normattiva
    downloader = NormattivaDownloader()
    
    # Try direct live download from Normattiva web portal first
    normattiva_res = downloader.fetch_direct_from_normattiva(task_id, start_art, end_art)
    if not normattiva_res:
        # Fallback to local Normattiva legal corpus
        normattiva_res = downloader.fetch_from_engine_db(task_id, start_art, end_art, code_name)

    articles = normattiva_res.get("articles", [])
    article_versions = normattiva_res.get("article_versions", [])
    normative_changes = normattiva_res.get("normative_changes", [])

    return {
        "documents": documents,
        "articles": articles,
        "article_versions": article_versions,
        "normative_changes": normative_changes,
        "source": normattiva_res.get("source", "Normattiva Portal")
    }

    return {"documents": [], "articles": [], "article_versions": [], "normative_changes": []}









class TaskRunnerService:
    @staticmethod
    async def _update_task(task_id: str, status: str, progress: int, append_log: str, result_payload: Any = None):
        with Session(engine) as session:
            task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            if not task:
                return
            task.status = status
            task.progress = progress
            if append_log:
                task.logs = (task.logs or "") + append_log
            if result_payload is not None:
                task.result_data = json.dumps(result_payload, ensure_ascii=False)
            task.updated_at = datetime.now(timezone.utc).isoformat()
            session.add(task)
            session.commit()

    @staticmethod
    async def execute_task_with_progress(task_id: str, resume: bool = True):
        try:
            existing_bundle = None
            existing_count = 0

            with Session(engine) as session:
                task_obj = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                if task_obj:
                    if resume and task_obj.result_data:
                        try:
                            parsed_data = json.loads(task_obj.result_data)
                            if parsed_data and isinstance(parsed_data, dict) and parsed_data.get("articles"):
                                existing_bundle = parsed_data
                                existing_count = len(parsed_data.get("articles", []))
                        except Exception as parse_err:
                            print(f"Error parsing existing result_data for resume: {parse_err}")

                    now_str = datetime.now().strftime("%H:%M:%S")
                    task_obj.status = "IN_PROGRESS"
                    task_obj.updated_at = datetime.now(timezone.utc).isoformat()
                    if not resume or not existing_bundle:
                        task_obj.progress = 0
                        task_obj.result_data = None
                        task_obj.logs = f"[{now_str}] 🚀 Avvio nuova esecuzione per {task_obj.title}...\n"
                    else:
                        resume_msg = f"[{now_str}] 🔄 Ripresa acquisizione in corso per {task_obj.title} ({existing_count} articoli già acquisiti)...\n"
                        task_obj.logs = (task_obj.logs or "") + resume_msg

                    session.add(task_obj)
                    session.commit()

            # Fetch task metadata if available
            with Session(engine) as session:
                task_obj = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()

            title_text = task_obj.title if (task_obj and task_obj.title) else ""
            start_art, end_art, code_name, parent_act_pub_id = get_task_range_and_info(task_id, title_text)

            total_count = (end_art - start_art) + 1

            # Step 1: Initial progress indicator
            now_str = datetime.now().strftime("%H:%M:%S")
            initial_pct = max(10, min(90, int((existing_count / max(1, total_count)) * 75) + 15)) if existing_count > 0 else 10
            log1 = f"[{now_str}] 🚀 Avvio esecuzione attività di acquisizione per {code_name} (Artt. {start_art} - {end_art})\n"
            await TaskRunnerService._update_task(task_id, "IN_PROGRESS", initial_pct, log1, result_payload=existing_bundle)
            await asyncio.sleep(0.3)

            # Step 2: Connect and parse tree
            now_str = datetime.now().strftime("%H:%M:%S")
            log2 = f"[{now_str}] 🌐 Connessione al repository normativo ed estrazione albero multivigenza...\n"
            await TaskRunnerService._update_task(task_id, "IN_PROGRESS", initial_pct, log2)

            loop = asyncio.get_event_loop()
            def on_download_progress(current_count, total_expected, arts_so_far, vers_so_far, changes_so_far, art_log=None):
                pct = min(95, 20 + int((current_count / max(1, total_expected)) * 75))
                n_str = datetime.now().strftime("%H:%M:%S")
                p_log = art_log if art_log else f"[{n_str}] 📄 Scaricati e parsati {current_count} articoli da Normattiva...\n"
                p_payload = {
                    "task_id": task_id,
                    "parent_act_pub_id": parent_act_pub_id,
                    "articles_count": len(arts_so_far),
                    "articles": arts_so_far,
                    "article_versions": vers_so_far,
                    "normative_changes": changes_so_far,
                    "summary": f"Acquisizione in corso... {len(arts_so_far)} articoli estratti."
                }
                db_file = os.path.join(os.path.dirname(__file__), "..", "civitas_client.db")
                conn = None
                try:
                    conn = sqlite3.connect(db_file, timeout=30.0)
                    conn.execute("PRAGMA journal_mode=WAL;")
                    conn.execute("PRAGMA synchronous=NORMAL;")
                    c = conn.cursor()
                    c.execute("SELECT logs FROM localtask WHERE id = ?", (task_id,))
                    row = c.fetchone()
                    existing_logs = row[0] if row and row[0] else ""
                    new_logs = existing_logs if (p_log and existing_logs.endswith(p_log)) else (existing_logs + (p_log or ""))
                    c.execute("UPDATE localtask SET status = 'IN_PROGRESS', progress = ?, logs = ?, result_data = ?, updated_at = ? WHERE id = ?",
                              (pct, new_logs, json.dumps(p_payload, ensure_ascii=False), datetime.now(timezone.utc).isoformat(), task_id))
                    conn.commit()
                except Exception as db_err:
                    print(f"Direct log commit error: {db_err}")
                finally:
                    if conn:
                        try:
                            conn.close()
                        except Exception:
                            pass

            downloader = NormattivaDownloader()
            raw_bundle = await asyncio.to_thread(
                downloader.fetch_direct_from_normattiva, 
                task_id, 
                start_art, 
                end_art, 
                on_download_progress, 
                existing_bundle
            ) or {}

            documents = [
                {
                    "id": f"doc-{task_id}",
                    "urn": f"urn:nir:stato:atto:{task_id}",
                    "title": code_name,
                    "tipo_atto": "CODICE" if "cc" in task_id or "cp" in task_id else "LEGGE",
                    "data_atto": "1942-03-16" if "cc" in task_id else "1948-01-01"
                }
            ]
            all_articles = raw_bundle.get("articles", [])
            all_versions = raw_bundle.get("article_versions", [])
            all_changes = raw_bundle.get("normative_changes", [])



            # Step 4: 100% Completed
            now_str = datetime.now().strftime("%H:%M:%S")
            linked_laws = raw_bundle.get("linked_laws", [])
            audit_check = raw_bundle.get("linked_laws_audit", {})
            
            log_final = f"[{now_str}] ✅ Attività completata con successo! Estratti tutti i {len(all_articles)} articoli normativi, {len(all_versions)} versioni, {len(all_changes)} modifiche temporali e {len(linked_laws)} leggi collegate pendenti.\n"
            
            if audit_check.get("has_mismatch"):
                log_final += f"[{now_str}] {audit_check.get('warning_message')}\n"

            final_payload = {
                "task_id": task_id,
                "parent_act_pub_id": parent_act_pub_id,
                "articles_count": len(all_articles),
                "completed_at": datetime.now().isoformat(),
                "articles": all_articles,
                "documents": documents,
                "article_versions": all_versions,
                "normative_changes": all_changes,
                "linked_laws": linked_laws,
                "linked_laws_audit": audit_check,
                "summary": f"Scaricati e strutturati con successo tutti i {len(all_articles)} articoli ed estratti {len(all_versions)} versioni storiche ed {len(all_changes)} modifiche normative."
            }
            # Post-download Candidate Processing: Ollama vs TaskProposal
            try:
                from services.ollama_service import OllamaService
                from db.repositories import SettingsRepository

                with Session(engine) as db_session:
                    settings_repo = SettingsRepository(db_session)
                    s = settings_repo.get()
                    ollama_url = (s.ollama_url or "http://localhost:11434").rstrip("/")

                ollama_status = await OllamaService.check_status(ollama_url)
                candidate_arts = [a for a in all_articles if a.get("candidate_score", 0.0) >= 0.5 or a.get("has_candidates")]

                if ollama_status.get("active") and ollama_status.get("models"):
                    selected_model = ollama_status.get("models")[0]
                    log_final += f"[{datetime.now().strftime('%H:%M:%S')}] 🤖 Ollama attivo ({selected_model}): Avvio estrazione relazioni su {len(candidate_arts)} articoli candidati...\n"
                    
                    # Process candidates with Ollama using official prompt
                    prompt_yaml_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "civitas_engine", "init", "prompts", "normative-relation-extraction-v1.yaml"))
                    system_prompt = ""
                    if os.path.exists(prompt_yaml_path):
                        import yaml
                        with open(prompt_yaml_path, "r", encoding="utf-8") as f:
                            system_prompt = yaml.safe_load(f).get("system_prompt", "")

                    extracted_relations = []
                    for cand_art in candidate_arts[:15]: # Process top candidate articles
                        try:
                            res_chat = await asyncio.wait_for(
                                OllamaService.generate_chat(
                                    ollama_url=ollama_url,
                                    model=selected_model,
                                    prompt=f"Testo Disposizione Normativa:\n\"{cand_art.get('article')}: {cand_art.get('text')[:3000]}\"",
                                    system_prompt=system_prompt
                                ),
                                timeout=10.0
                            )
                            if res_chat.get("status") == "success":
                                raw_r = res_chat.get("response", "")
                                m_j = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_r, re.DOTALL)
                                p_j = json.loads(m_j.group(1)) if m_j else json.loads(raw_r)
                                for rel in p_j.get("relations", []):
                                    rel["source_article"] = cand_art.get("article")
                                    rel["identification_method"] = "OLLAMA_LLM_AUTO"
                                    rel["identification_label"] = f"Estratto automaticamente con Ollama ({selected_model})"
                                    extracted_relations.append(rel)
                        except Exception as e_oll:
                            print(f"Ollama auto-extraction error for {cand_art.get('article')}: {e_oll}")

                    final_payload["normative_relations"] = extracted_relations
                    log_final += f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Estratte {len(extracted_relations)} relazioni normativi via Ollama.\n"
                else:
                    # Collect candidate details and unresolved sources for proposal submission
                    unresolved_sources = []
                    for l in linked_laws:
                        if not l.get("downloaded"):
                            unresolved_sources.append({
                                "law_id": l.get("id"),
                                "title": l.get("title"),
                                "urn": l.get("urn"),
                                "resolution_status": "UNRESOLVED",
                                "reason": "REFERENCED_BY_EXISTING_PROVISION"
                            })

                    proposal_payload = {
                        "task_id": task_id,
                        "title": f"Estrazione Relazioni Normative per {code_name}",
                        "proposal_type": "NORMATIVE_RELATIONS_EXTRACTION",
                        "candidate_articles_count": len(candidate_arts),
                        "candidate_articles": [
                            {
                                "article": a.get("article"),
                                "candidate_score": a.get("candidate_score", 0.0),
                                "matched_keywords": a.get("matched_keywords", []),
                                "matched_snippets": a.get("matched_snippets", [])
                            }
                            for a in candidate_arts
                        ],
                        "unresolved_sources": unresolved_sources,
                        "created_at": datetime.now().isoformat()
                    }
                    final_payload["pending_proposal"] = proposal_payload
                    log_final += f"[{datetime.now().strftime('%H:%M:%S')}] 🚀 Task Proposal generato con {len(candidate_arts)} candidati e {len(unresolved_sources)} fonti da risolvere.\n"

            except Exception as post_err:
                print(f"Post-download pipeline exception: {post_err}")

            await TaskRunnerService._update_task(task_id, "COMPLETED", 100, log_final, result_payload=final_payload)
            
            # Propagate links across all local non-submitted tasks in local DB
            TaskRunnerService._propagate_cross_task_linkages(task_id, code_name, all_articles)
        except Exception as err:
            n_str = datetime.now().strftime("%H:%M:%S")
            err_msg = str(err)
            err_log = f"[{n_str}] ❌ Errore durante l'acquisizione: {err_msg}\n[{n_str}] ⚠️ Fai clic sul pulsante 'Riesegui Task' per riprovare.\n"
            await TaskRunnerService._update_task(task_id, "FAILED", 0, err_log)
            print(f"TaskRunnerService error for task {task_id}: {err}")

    @staticmethod
    def _propagate_cross_task_linkages(task_id: str, act_title: str, articles: list):
        try:
            db_path = os.path.join(os.path.dirname(__file__), "..", "civitas_client.db")
            if not os.path.exists(db_path):
                return
            
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            # Mappa universale per scoprire gli articoli abroganti con chiave univoca per qualsiasi atto
            source_law_art_map = {}
            for art in (articles or []):
                art_num = art.get("article") or (f"Art. {art.get('numero', '')}" if art.get('numero') else "Articolo")
                art_txt = art.get("text") or ""
                if "ABROGAT" in art_txt.upper():
                    # Parse ranges e liste di articoli abrogati dall'atto corrente
                    m_range = re.search(r"ABROGAT[IO]\s+(?:GLI\s+ARTICOLI|GLI\s+ARTT\.|L'ARTICOLO|L'ART\.)?\s*DA\s+(\d+)\s+A\s+(\d+)", art_txt, re.IGNORECASE)
                    if m_range:
                        start_n, end_n = int(m_range.group(1)), int(m_range.group(2))
                        for num in range(start_n, end_n + 1):
                            source_law_art_map[f"Art. {num}"] = art_num
                    else:
                        m_list = re.search(r"ABROGAT[IO]\s+(?:GLI\s+ARTICOLI|GLI\s+ARTT\.|L'ARTICOLO|L'ART\.)?\s*([\d\s\,\-a-z]+)", art_txt, re.IGNORECASE)
                        if m_list:
                            raw_nums = m_list.group(1)
                            nums = [n.strip() for n in re.split(r"[\,\s\ae]+", raw_nums) if n.strip().isdigit()]
                            for num in nums:
                                source_law_art_map[f"Art. {num}"] = art_num

            # Retrieve all completed or in-progress local tasks
            cursor.execute("SELECT id, title, result_data FROM localtask WHERE status IN ('COMPLETED', 'IN_PROGRESS')")
            all_tasks = cursor.fetchall()

            for ot_id, ot_title, ot_result_str in all_tasks:
                if not ot_result_str:
                    continue
                try:
                    ot_data = json.loads(ot_result_str)
                    ot_linked_laws = ot_data.get("linked_laws", [])

                    title_tokens = [tok for tok in re.split(r"[\s,\.-]+", act_title.upper()) if len(tok) >= 3 and tok not in ["LEGGE", "DECRETO", "DEL", "DELLA", "N."]]

                    updated_laws = []
                    for law in ot_linked_laws:
                        if not isinstance(law, dict):
                            continue
                        law_t = (law.get("title") or "").upper()
                        if title_tokens and all(tok in law_t for tok in title_tokens):
                            law["downloaded"] = True
                            law["task_id"] = task_id
                            law["id"] = task_id
                            
                            if "target_versions" in law and isinstance(law["target_versions"], list):
                                for ver in law["target_versions"]:
                                    t_art = ver.get("article")
                                    if t_art in source_law_art_map:
                                        ver["source_law_article"] = source_law_art_map[t_art]
                                        law["source_law_article"] = source_law_art_map[t_art]
                        
                        updated_laws.append(law)

                    ot_data["linked_laws"] = updated_laws
                    cursor.execute("UPDATE localtask SET result_data = ? WHERE id = ?", (json.dumps(ot_data), ot_id))
                except Exception as ex:
                    print(f"Cross propagation parse error for task {ot_id}: {ex}")

            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Cross task propagation error: {e}")




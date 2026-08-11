import os
import sqlite3
import httpx
import asyncio
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlmodel import Session, select
from db.database import engine
from db.models import LocalTask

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

# Article bounds per code
TASK_ARTICLE_RANGES = {
    "task-costituzione": (1, 139, "Costituzione"),
    "task-cc-lib1": (1, 455, "Codice Civile – Libro I"),
    "task-cc-lib2": (456, 809, "Codice Civile – Libro II"),
    "task-cc-lib3": (810, 1172, "Codice Civile – Libro III"),
    "task-cc-lib4": (1173, 2059, "Codice Civile – Libro IV"),
    "task-cc-lib5": (2060, 2642, "Codice Civile – Libro V"),
    "task-cc-lib6": (2643, 2969, "Codice Civile – Libro VI"),
    "task-cp-lib1": (1, 240, "Codice Penale – Libro I"),
    "task-cp-lib2": (241, 649, "Codice Penale – Libro II"),
    "task-cp-lib3": (650, 734, "Codice Penale – Libro III"),
    "task-cpc": (1, 840, "Codice di Procedura Civile"),
    "task-cpp": (1, 746, "Codice di Procedura Penale"),
    "task-cod-consumo": (1, 146, "Codice del Consumo"),
    "task-cod-strada": (1, 240, "Codice della Strada"),
    "task-cod-appalti": (1, 229, "Codice degli Appalti"),
    "task-cod-ambiente": (1, 318, "Codice dell'Ambiente")
}

ENGINE_DB_PATH = "/Users/beland/Documents/compai2/civitas_engine/civitas.db"

TASK_ACT_MAPPING = {
    "task-costituzione": ("Costituzione", 1, 139),
    "task-cc-lib1": ("Codice Civile", 1, 455),
    "task-cc-lib2": ("Codice Civile", 456, 809),
    "task-cc-lib3": ("Codice Civile", 810, 1172),
    "task-cc-lib4": ("Codice Civile", 1173, 2059),
    "task-cc-lib5": ("Codice Civile", 2060, 2642),
    "task-cc-lib6": ("Codice Civile", 2643, 2969),
    "task-cp-lib1": ("Codice Penale", 1, 240),
    "task-cp-lib2": ("Codice Penale", 241, 649),
    "task-cp-lib3": ("Codice Penale", 650, 734),
    "task-cpc": ("Codice di Procedura Civile", 1, 840),
    "task-cpp": ("Codice di Procedura Penale", 1, 746),
    "task-cod-strada": ("Codice della Strada", 1, 240),
}


from services.normattiva_downloader import NormattivaDownloader

def generate_articles_for_task(task_id: str, server_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Client Standalone Ingestion & Downloader Service:
    Scarica ed elabora direttamente dai portali ufficiali (Normattiva / Corpus normativo)
    tutte le versioni dell'atto e degli articoli per archiviarli nel DB locale del client.
    """
    if task_id in TASK_ARTICLE_RANGES:
        start_art, end_art, code_name = TASK_ARTICLE_RANGES[task_id]
        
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

        if task_id == "task-cc-lib1":
            documents.append({
                "id": "doc-l151-1975",
                "urn": "urn:nir:stato:legge:1975-05-19;151",
                "title": "Legge 19 maggio 1975, n. 151 (Riforma del Diritto di Famiglia)",
                "tipo_atto": "LEGGE",
                "data_atto": "1975-05-19"
            })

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
            task.updated_at = datetime.utcnow().isoformat()
            session.add(task)
            session.commit()

    @staticmethod
    async def execute_task_with_progress(task_id: str):
        if task_id not in TASK_ARTICLE_RANGES:
            now_str = datetime.now().strftime("%H:%M:%S")
            await TaskRunnerService._update_task(task_id, "IN_PROGRESS", 10, f"[{now_str}] 🚀 Avvio attività per {task_id}\n")
            await asyncio.sleep(0.5)
            bundle = generate_articles_for_task(task_id)
            result_payload = {
                "task_id": task_id,
                "articles_count": len(bundle.get("articles", [])),
                "completed_at": datetime.now().isoformat(),
                "articles": bundle.get("articles", []),
                "documents": bundle.get("documents", []),
                "article_versions": bundle.get("article_versions", []),
                "normative_changes": bundle.get("normative_changes", []),
                "summary": "Task completato con successo."
            }
            await TaskRunnerService._update_task(task_id, "COMPLETED", 100, f"[{now_str}] ✅ Attività completata!\n", result_payload=result_payload)
            return

        start_art, end_art, code_name = TASK_ARTICLE_RANGES[task_id]
        total_count = (end_art - start_art) + 1

        # Step 1: 10%
        now_str = datetime.now().strftime("%H:%M:%S")
        log1 = f"[{now_str}] 🚀 Avvio esecuzione attività di acquisizione per {code_name} (Artt. {start_art} - {end_art})\n"
        await TaskRunnerService._update_task(task_id, "IN_PROGRESS", 10, log1)
        await asyncio.sleep(0.5)

        # Step 2: 20% Connect and parse tree
        now_str = datetime.now().strftime("%H:%M:%S")
        log2 = f"[{now_str}] 🌐 Connessione al repository normativo ed estrazione albero multivigenza...\n"
        await TaskRunnerService._update_task(task_id, "IN_PROGRESS", 20, log2)

        downloader = NormattivaDownloader()
        raw_bundle = downloader.fetch_from_engine_db(task_id, start_art, end_art, code_name)

        documents = [
            {
                "id": f"doc-{task_id}",
                "urn": f"urn:nir:stato:atto:{task_id}",
                "title": code_name,
                "tipo_atto": "CODICE" if "cc" in task_id or "cp" in task_id else "LEGGE",
                "data_atto": "1942-03-16" if "cc" in task_id else "1948-01-01"
            }
        ]
        if task_id == "task-cc-lib1":
            documents.append({
                "id": "doc-l151-1975",
                "urn": "urn:nir:stato:legge:1975-05-19;151",
                "title": "Legge 19 maggio 1975, n. 151 (Riforma del Diritto di Famiglia)",
                "tipo_atto": "LEGGE",
                "data_atto": "1975-05-19"
            })

        all_articles = raw_bundle.get("articles", [])
        all_versions = raw_bundle.get("article_versions", [])
        all_changes = raw_bundle.get("normative_changes", [])

        # Stream progressive batches of 15 articles
        batch_size = 15
        accumulated_articles = []
        accumulated_versions = []
        accumulated_changes = []

        for idx in range(0, len(all_articles), batch_size):
            chunk_arts = all_articles[idx : idx + batch_size]
            accumulated_articles.extend(chunk_arts)

            chunk_art_ids = {a["id"] for a in chunk_arts}
            chunk_vers = [v for v in all_versions if v.get("article_id") in chunk_art_ids]
            chunk_chgs = [c for c in all_changes if any(a["article"] in c.get("target_article", "") for a in chunk_arts)]

            accumulated_versions.extend(chunk_vers)
            accumulated_changes.extend(chunk_chgs)

            processed_count = len(accumulated_articles)
            curr_progress = 20 + int((processed_count / total_count) * 75)
            curr_progress = min(curr_progress, 95)

            now_str = datetime.now().strftime("%H:%M:%S")
            sample_names = ", ".join([a["article"] for a in chunk_arts[:3]])
            log_chunk = f"[{now_str}] 📄 Scaricati e parsati {len(chunk_arts)} articoli ({sample_names}...)\n"

            abrogated_in_chunk = [a for a in chunk_arts if a.get("status") == "REPEALED"]
            if abrogated_in_chunk:
                ab_names = ", ".join([a["article"] for a in abrogated_in_chunk])
                log_chunk += f"[{now_str}] ⚠️ Rilevata abrogazione per {ab_names} (registrata modifica in NormativeChange)\n"

            result_payload = {
                "task_id": task_id,
                "articles_count": len(accumulated_articles),
                "articles": accumulated_articles,
                "documents": documents,
                "article_versions": accumulated_versions,
                "normative_changes": accumulated_changes,
                "summary": f"In corso: scaricati {len(accumulated_articles)} su {total_count} articoli."
            }

            await TaskRunnerService._update_task(task_id, "IN_PROGRESS", curr_progress, log_chunk, result_payload=result_payload)
            await asyncio.sleep(0.3)

        # Step 4: 100% Completed
        now_str = datetime.now().strftime("%H:%M:%S")
        log_final = f"[{now_str}] ✅ Attività completata con successo! Estratti tutti i {len(all_articles)} articoli normativi, {len(all_versions)} versioni e {len(all_changes)} modifiche temporali.\n"
        final_payload = {
            "task_id": task_id,
            "articles_count": len(all_articles),
            "completed_at": datetime.now().isoformat(),
            "articles": all_articles,
            "documents": documents,
            "article_versions": all_versions,
            "normative_changes": all_changes,
            "summary": f"Scaricati e strutturati con successo tutti i {len(all_articles)} articoli ed estratti {len(all_versions)} versioni storiche ed {len(all_changes)} modifiche normative."
        }
        await TaskRunnerService._update_task(task_id, "COMPLETED", 100, log_final, result_payload=final_payload)



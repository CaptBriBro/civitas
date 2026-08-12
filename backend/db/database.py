from sqlmodel import SQLModel, Session, create_engine, select
try:
    from config import settings
    from db.models import LocalSettings, CachedPrompt, LocalTask
except ModuleNotFoundError:
    from civitas_cli.backend.config import settings
    from civitas_cli.backend.db.models import LocalSettings, CachedPrompt, LocalTask

import os
DB_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sqlite_file_name = os.path.join(DB_DIR, "civitas_client.db")
sqlite_url = f"sqlite:///{sqlite_file_name}"

from sqlalchemy.event import listens_for

engine = create_engine(
    sqlite_url,
    connect_args={
        "check_same_thread": False,
        "timeout": 30.0
    }
)

@listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=30000;")
    cursor.close()


def init_db():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        # Check if LocalSettings exists
        s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
        if not s:
            s = LocalSettings(
                id=1,
                civitas_mode=settings.CIVITAS_MODE,
                civitas_dev_url=settings.CIVITAS_DEV_SERVER,
                civitas_remote_url=settings.CIVITAS_REMOTE_SERVER,
                ollama_url=settings.OLLAMA_URL
            )
            session.add(s)

        # Seed initial default prompts if empty
        prompts = session.exec(select(CachedPrompt)).all()
        if not prompts:
            session.add(CachedPrompt(
                id="legal_rule_extraction",
                name="Estrattore Regole Giuridiche",
                description="Converti testi normativi in strutture formali LEGAL_RULE con condizioni ed effetti.",
                template="Sei un assistente esperto in modellazione giuridica formale per Civitas.\nIl tuo compito è analizzare il seguente testo normativo e convertirlo in una regola giuridica formale:\n\nTesto Normativo:\n\"{legal_text}\"\n\nGenera esclusivamente un array JSON Patch RFC 6902 valido con /data/name, /data/conditions, /data/effects.",
                version="1.0.0"
            ))
            session.add(CachedPrompt(
                id="json_patch_generator",
                name="Generatore JSON Patch RFC 6902",
                description="Genera operazioni JSON Patch RFC 6902 pulite ed essenziali.",
                template="Sei un generatore deterministico di patch JSON RFC 6902 per Civitas.\nAnalizza l'oggetto base e le modifiche richieste, poi produci esclusivamente le operazioni necessarie.",
                version="1.0.0"
            ))
            session.add(CachedPrompt(
                id="proposal_review_summary",
                name="Sintesi Revisione Proposta per Reviewer",
                description="Genera una sintesi chiara di 3 frasi con raccomandazione finale per il reviewer.",
                template="Analizza la proposta di modifica per l'oggetto {target_type} ({target_id}).\nPatch: {patch_json}\nMotivazioni: {reasons}\n\nGenera una sintesi di 3 frasi evidenziando: 1. Impatto semantico. 2. Rischi. 3. Raccomandazione finale (APPROVE/REJECT).",
                version="1.0.0"
            ))
            session.add(CachedPrompt(
                id="batch_article_parser",
                name="Parser Articoli di Codice Normativo",
                description="Estrae il numero articolo, la rubrica ed il testo da blocchi di testo normativo.",
                template="Analizza il seguente testo estratto da un codice normativo ed estrai articolo per articolo:\nRestituisci un JSON con una lista di oggetti: article_num, rubrica, text.",
                version="1.0.0"
            ))


        # Synchronize default tasks on startup
        try:
            from services.task_runner import TASK_ARTICLE_RANGES
            existing_task_ids = {t.id for t in session.exec(select(LocalTask)).all()}
            for tid, (start_art, end_art, title, act_id) in TASK_ARTICLE_RANGES.items():
                if tid not in existing_task_ids:
                    desc = f"Scaricamento e parsing strutturato degli Artt. {start_art} - {end_art}."
                    session.add(LocalTask(
                        id=tid,
                        title=title,
                        description=desc,
                        task_type="DOWNLOAD_ARTICLES",
                        status="PENDING",
                        progress=0,
                        logs="Attività pronta per l'acquisizione diretta da Normattiva.\n"
                    ))
        except Exception as err:
            print(f"Error syncing default tasks: {err}")

        # Clean any stale tasks left IN_PROGRESS from previous session crashes
        try:
            stale_tasks = session.exec(select(LocalTask).where(LocalTask.status == "IN_PROGRESS")).all()
            for st in stale_tasks:
                if not st.result_data:
                    st.status = "PENDING"
                    st.progress = 0
                    st.logs = "⚠️ Sessione precedente interrotta. Fai clic su 'Esegui' per riavviare l'acquisizione.\n"
                    session.add(st)
            session.commit()
        except Exception as e:
            print(f"Stale tasks cleanup error: {e}")


def get_session():
    with Session(engine) as session:
        yield session

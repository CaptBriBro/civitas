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


def _migrate_db_schema():
    import sqlite3
    if not os.path.exists(sqlite_file_name):
        return
    try:
        conn = sqlite3.connect(sqlite_file_name)
        cursor = conn.cursor()
        
        # 1. localsettings table migration
        cursor.execute("PRAGMA table_info(localsettings);")
        ls_cols = [info[1] for info in cursor.fetchall()]
        if ls_cols:
            if "server_auth_token" not in ls_cols:
                cursor.execute("ALTER TABLE localsettings ADD COLUMN server_auth_token TEXT;")
            if "target_civitas_url" not in ls_cols:
                cursor.execute("ALTER TABLE localsettings ADD COLUMN target_civitas_url TEXT DEFAULT 'http://localhost:8030';")
            if "user_identity" not in ls_cols:
                cursor.execute("ALTER TABLE localsettings ADD COLUMN user_identity TEXT;")
            if "default_ollama_model" not in ls_cols:
                cursor.execute("ALTER TABLE localsettings ADD COLUMN default_ollama_model TEXT DEFAULT 'llama3.1:latest';")
        
        cursor.execute("UPDATE localsettings SET id = 'default' WHERE id = 1 OR id = '1';")

        # 2. cachedprompt table migration
        cursor.execute("PRAGMA table_info(cachedprompt);")
        cp_cols = [info[1] for info in cursor.fetchall()]
        if cp_cols:
            if "created_at" not in cp_cols:
                cursor.execute("ALTER TABLE cachedprompt ADD COLUMN created_at TEXT;")
                
        # 3. localproposal table migration
        cursor.execute("PRAGMA table_info(localproposal);")
        prop_cols = [info[1] for info in cursor.fetchall()]
        if prop_cols:
            if "server_proposal_id" not in prop_cols:
                cursor.execute("ALTER TABLE localproposal ADD COLUMN server_proposal_id TEXT;")
            if "created_at" not in prop_cols:
                cursor.execute("ALTER TABLE localproposal ADD COLUMN created_at TEXT;")
            if "updated_at" not in prop_cols:
                cursor.execute("ALTER TABLE localproposal ADD COLUMN updated_at TEXT;")

        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Migration DB schema warning: {e}")

def init_db():
    _migrate_db_schema()
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        # Check if LocalSettings exists
        s = session.exec(select(LocalSettings)).first()
        if not s:
            s = LocalSettings(
                id="default",
                target_civitas_url=getattr(settings, "CIVITAS_DEV_SERVER", "http://localhost:8030"),
                ollama_url=getattr(settings, "OLLAMA_URL", "http://localhost:11434")
            )
            session.add(s)
            session.commit()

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
            session.add(CachedPrompt(
                id="normative_relation_extraction",
                name="Estrazione Relazioni Normative e Rinvii (Prompt v1)",
                description="Estrazione strutturata delle relazioni esplicite tra disposizioni normative per famiglie e tipi.",
                template="Sei un componente di estrazione strutturata di un sistema di rappresentazione della normativa italiana.\n\nIl tuo compito e' identificare ESCLUSIVAMENTE le relazioni esplicitamente espresse nel testo fornito tra la disposizione corrente e altre disposizioni.\n\nREGOLE TASSATIVE DI TARGET RESOLUTION:\n1. Ogni qual volta nel testo compare la menzione o citazione di un articolo specifico (es. 'art. 3', 'articolo 5'), DEVI ESTRARRE OBBLIGATORIAMENTE il riferimento normativo numerico in target.provision.article (es. 'Art. 3').\n2. Il campo target.raw_text DEVE riportare la dicitura esatta della citazione.\n\nTASSONOMIA: REFERENCE, APPLICATION, PRECEDENCE, CONDITION, AMENDMENT.",
                version="1.0.0"
            ))
            session.add(CachedPrompt(
                id="law_abrogation_verification",
                name="Verifica Abrogazione Legge",
                description="Verifica e convalida delle clausole di abrogazione e delle leggi collegate.",
                template="Sei un sistema esperto di analisi giuridica ed estrazione strutturata delle abrogazioni normative per Civitas.\n\nAnalizza il testo ed estrai is_abrogated, repealing_law_title, repealing_law_urn, repealing_source_article, abrogation_type, confidence, explanation.\n\nSE L'ARTICOLO DELL'ATTO ABROGANTE NON E' CITATO ESPRESSAMENTE, DEVI TASSATIVAMENTE RESTITUIRE null in repealing_source_article. NON SCRIVERE MAI '(ipotesi)', '(presunto)' O ALTRI COMMENTI!",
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

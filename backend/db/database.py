from sqlmodel import SQLModel, Session, create_engine, select
from config import settings
from db.models import LocalSettings, CachedPrompt, LocalTask

sqlite_file_name = "civitas_client.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

engine = create_engine(sqlite_url, connect_args={"check_same_thread": False})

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


        # Seed initial real legal tasks if empty
        tasks = session.exec(select(LocalTask)).all()
        if not tasks:
            initial_tasks = [
                # Costituzione & Fonti Primarie
                ("task-costituzione", "Costituzione della Repubblica Italiana", "Scaricamento, estrazione e strutturazione degli Artt. 1-139 e Principi Fondamentali.", "DOWNLOAD_ARTICLES"),
                # Codice Civile (Libri I - VI)
                ("task-cc-lib1", "Codice Civile – Libro I (Delle Persone e della Famiglia)", "Scaricamento e parsing strutturato degli Artt. 1 - 455 c.c.", "DOWNLOAD_ARTICLES"),
                ("task-cc-lib2", "Codice Civile – Libro II (Delle Successioni)", "Scaricamento e parsing strutturato degli Artt. 456 - 809 c.c.", "DOWNLOAD_ARTICLES"),
                ("task-cc-lib3", "Codice Civile – Libro III (Della Proprietà)", "Scaricamento e parsing strutturato degli Artt. 810 - 1172 c.c.", "DOWNLOAD_ARTICLES"),
                ("task-cc-lib4", "Codice Civile – Libro IV (Delle Obbligazioni)", "Scaricamento e parsing strutturato degli Artt. 1173 - 2059 c.c.", "DOWNLOAD_ARTICLES"),
                ("task-cc-lib5", "Codice Civile – Libro V (Del Lavoro e delle Società)", "Scaricamento e parsing strutturato degli Artt. 2060 - 2642 c.c.", "DOWNLOAD_ARTICLES"),
                ("task-cc-lib6", "Codice Civile – Libro VI (Della Tutela dei Diritti)", "Scaricamento e parsing strutturato degli Artt. 2643 - 2969 c.c.", "DOWNLOAD_ARTICLES"),
                # Codice Penale (Libri I - III)
                ("task-cp-lib1", "Codice Penale – Libro I (Dei Reati in Generale)", "Scaricamento e parsing strutturato degli Artt. 1 - 240 c.p.", "DOWNLOAD_ARTICLES"),
                ("task-cp-lib2", "Codice Penale – Libro II (Dei Delitti in Particolare)", "Scaricamento e parsing strutturato degli Artt. 241 - 649 c.p.", "DOWNLOAD_ARTICLES"),
                ("task-cp-lib3", "Codice Penale – Libro III (Delle Contravvenzioni)", "Scaricamento e parsing strutturato degli Artt. 650 - 734 c.p.", "DOWNLOAD_ARTICLES"),
                # Codici di Procedura
                ("task-cpc", "Codice di Procedura Civile (CPC)", "Scaricamento e canonizzazione Artt. 1 - 840 c.p.c.", "DOWNLOAD_ARTICLES"),
                ("task-cpp", "Codice di Procedura Penale (CPP)", "Scaricamento e canonizzazione Artt. 1 - 746 c.p.p.", "DOWNLOAD_ARTICLES"),
                # Codici di Settore Speciali
                ("task-cod-consumo", "Codice del Consumo (D.Lgs. 206/2005)", "Scaricamento e parsing delle clausole vessatorie e diritti consumatore (Artt. 1 - 146).", "DOWNLOAD_ARTICLES"),
                ("task-cod-strada", "Codice della Strada (D.Lgs. 285/1992)", "Scaricamento e canonizzazione norme sulla circolazione e sanzioni (Artt. 1 - 240).", "DOWNLOAD_ARTICLES"),
                ("task-cod-appalti", "Codice degli Appalti (D.Lgs. 36/2023)", "Scaricamento del nuovo Codice dei Contratti Pubblici (Artt. 1 - 229).", "DOWNLOAD_ARTICLES"),
                ("task-cod-ambiente", "Codice dell'Ambiente (D.Lgs. 152/2006)", "Scaricamento e parsing Testo Unico Ambientale (Artt. 1 - 318).", "DOWNLOAD_ARTICLES"),
                # Verifiche & Grafi
                ("task-updates", "Verifica Aggiornamenti Gazzetta Ufficiale e Normattiva", "Monitoraggio automatico fonti ufficiali per rilevare novelle legislative.", "CHECK_UPDATES"),
                ("task-mentions", "Generazione Graph Menzioni e Dipendenze Tra Fattispecie", "Mappatura dei raccordi normativi e riferimenti incrociati tra i codici.", "GENERATE_MENTIONS")
            ]
            for tid, title, desc, ttype in initial_tasks:
                session.add(LocalTask(
                    id=tid,
                    title=title,
                    description=desc,
                    task_type=ttype,
                    status="PENDING",
                    progress=0
                ))


        session.commit()

def get_session():
    with Session(engine) as session:
        yield session

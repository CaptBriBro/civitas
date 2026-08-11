# Civitas Client & Local Workspace

Client autonomo e self-contained con interfaccia grafica Svelte e server locale Python FastAPI per collaborare con la piattaforma **Civitas Knowledge Base**.

---

## Prerequisiti
- **Node.js** (v18 o superiore) ed **npm**
- **Miniconda** o **Anaconda** (ambiente Conda `compai` con **Python 3.13**)
- **Ollama** (opzionale ma consigliato per i modelli LLM locali)

---

## Installazione Guidata

### Linux / macOS
Apri il terminale nella cartella `civitas_client` ed esegui:
```bash
chmod +x setup.sh start.sh
./setup.sh
```

### Windows
Apri il Prompt dei Comandi (cmd) o PowerShell ed esegui:
```cmd
setup.bat
```

Lo script di setup effettua automaticamente:
1. Verifica della presenza di Node.js ed npm.
2. Verifica ed eventuale creazione dell'ambiente Conda `compai` con **Python 3.13**.
3. Installazione di tutte le dipendenze Python del backend locale.
4. Installazione dei pacchetti npm per il frontend Svelte.
5. Inizializzazione del file `.env`.

---

## Avvio dell'Applicazione

### 1. Modalità DEV (Lavoro con `civitas_backend` Locale)
Se desideri scaricare i compiti ed inviare le proposte al server Civitas in esecuzione sul tuo computer locale (`http://localhost:8069`):

**Linux / macOS:**
```bash
./start.sh --dev
```

**Windows:**
```cmd
start.bat --dev
```

### 2. Modalità Standard / Remota (Lavoro con Server Civitas Remoto)
Se desideri collegarti al server remoto ufficiale Civitas:

**Linux / macOS:**
```bash
./start.sh
```

**Windows:**
```cmd
start.bat
```

---

## Indirizzi ed Interfacce
- **Frontend Web UI**: [http://localhost:5169](http://localhost:5169)
- **Backend Client API**: [http://localhost:8069/api](http://localhost:8069/api)
- **Documentazione Swagger API**: [http://localhost:8069/docs](http://localhost:8069/docs)

---

## Caratteristiche Principali
1. **Modalità Guest & Autenticazione**: Navigazione, test LLM, benchmark hardware, consultazione compiti e creazione bozze libere. Il token di accesso è richiesto solo per inviare formalmente le proposte.
2. **Dashboard Attività Civitas**: Esplora e completa i compiti richiesti dalla community (download articoli, verifiche normative, menzioni).
3. **Gestore Ollama & Benchmark Hardware**:
   - Check dello stato Ollama con porta custom configurabile da UI (es. `http://localhost:11434` o `11435`).
   - Analisi automatica di RAM, CPU e GPU per raccomandare la taglia ideale dei modelli (1B, 3B, 7B, 14B).
   - Form di download diretto dei modelli Ollama da interfaccia web.
4. **LLM Playground & Civitas Prompts**: Chat con i modelli locali e consultazione dei prompt ufficiali di default di Civitas.

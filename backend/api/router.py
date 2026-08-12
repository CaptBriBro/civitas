import os
import re
import uuid
import json
import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from pydantic import BaseModel

from db.database import get_session
from db.models import LocalSettings, LocalTask, LocalProposal, CachedPrompt
from db.repositories import SettingsRepository, TaskRepository, ProposalRepository, PromptRepository
from services.ollama_service import OllamaService
from services.civitas_server_client import CivitasServerClient
from services.task_runner import TaskRunnerService

api_router = APIRouter()

# Schema models
class SettingsUpdateSchema(BaseModel):
    target_civitas_url: Optional[str] = None
    ollama_url: Optional[str] = None
    user_identity: Optional[str] = None
    server_auth_token: Optional[str] = None

class ProposalCreateSchema(BaseModel):
    title: str
    target_type: str
    target_id: Optional[str] = None
    reason: str
    patch_json: str

class OllamaPullSchema(BaseModel):
    model_name: str

class OllamaChatSchema(BaseModel):
    model: str
    prompt: str
    system_prompt: Optional[str] = None

class NormativeReferencesExtractSchema(BaseModel):
    task_id: str
    target_article: Optional[str] = None
    model: Optional[str] = None
    text_to_analyze: Optional[str] = None

class AbrogationVerifySchema(BaseModel):
    task_id: str
    law_id: str
    target_article: str
    text_to_verify: Optional[str] = None
    model: Optional[str] = None

# Settings endpoints
@api_router.get("/settings")
def get_settings(session: Session = Depends(get_session)):
    repo = SettingsRepository(session)
    return repo.get()

@api_router.post("/settings")
def update_settings(data: SettingsUpdateSchema, session: Session = Depends(get_session)):
    repo = SettingsRepository(session)
    s = repo.get()
    
    if data.target_civitas_url is not None:
        s.target_civitas_url = data.target_civitas_url.rstrip("/")
    if data.ollama_url is not None:
        s.ollama_url = data.ollama_url.rstrip("/")
    if data.user_identity is not None:
        s.user_identity = data.user_identity
    if data.server_auth_token is not None:
        s.server_auth_token = data.server_auth_token
    
    session.add(s)
    session.commit()
    session.refresh(s)
    return s

@api_router.get("/server/status")
@api_router.get("/health")
async def get_server_status(session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    target_url = s.target_civitas_url or "http://localhost:8030"
    mode = "dev" if ("localhost" in target_url or "127.0.0.1" in target_url or "8030" in target_url) else "remote"

    return {
        "connected": True,
        "server_url": target_url,
        "status": "online",
        "mode": mode,
        "has_token": bool(s.server_auth_token),
        "user_identity": s.user_identity
    }

@api_router.get("/tasks")
async def list_tasks(session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    task_repo = TaskRepository(session)
    proposal_repo = ProposalRepository(session)
    
    s = settings_repo.get()
    target_url = s.target_civitas_url or "http://localhost:8030"

    # Sync server tasks if available (only if target_url points to an external server, not self port 8030)
    if target_url and "8030" not in target_url:
        try:
            server_tasks = await CivitasServerClient.fetch_official_tasks(target_url)
            if server_tasks:
                for st in server_tasks:
                    tid = str(st.get("id"))
                    existing = task_repo.get_by_id(tid)
                    title = f"Review Task {st.get('target_type')} ({st.get('target_id', '')})"
                    desc = f"Attività di review e propagazione per il target {st.get('target_id')}"
                    if existing:
                        existing.status = st.get("status", existing.status)
                        task_repo.save(existing)
                    else:
                        task_repo.save(LocalTask(
                            id=tid,
                            title=title,
                            description=desc,
                            task_type="REVIEW_PROPAGATION",
                            status=st.get("status", "PENDING"),
                            progress=100 if st.get("status") == "RESOLVED" else 0
                        ))
        except Exception as sync_err:
            print(f"Warning: sync server tasks skipped: {sync_err}")

    local_tasks = task_repo.get_all()
    if not local_tasks:
        from db.database import init_db
        init_db()
        local_tasks = task_repo.get_all()

    for t in local_tasks:
        # Extract target_act_id dynamically from result_data
        parsed_result = {}
        if t.result_data:
            try:
                parsed_result = json.loads(t.result_data) if isinstance(t.result_data, str) else t.result_data
            except Exception:
                pass
        target_act_id = parsed_result.get("parent_act_pub_id") or t.id

        p = proposal_repo.get_by_task_id(t.id)

        if (target_url and "8030" not in target_url) and (t.status in ("SUBMITTED", "REJECTED", "APPROVED") or (p and p.server_proposal_id)):
            try:
                proposal_id = p.server_proposal_id if p else None
                remote_res = await CivitasServerClient.check_proposal_remote_status(
                    target_url, 
                    proposal_id=proposal_id, 
                    target_id=target_act_id
                )

                if remote_res.get("exists") is False:
                    # Backend DB was wiped/reset -> If result_data is present, mark as COMPLETED (100%), otherwise PENDING (0%)
                    if t.result_data:
                        t.status = "COMPLETED"
                        t.progress = 100
                    else:
                        t.status = "PENDING"
                        t.progress = 0
                    if p:
                        session.delete(p)
                    session.add(t)
                elif remote_res.get("exists") is True:
                    rdata = remote_res.get("data", {})
                    rstatus = rdata.get("status")
                    if rstatus == "REJECTED":
                        t.status = "REJECTED"
                        if p:
                            p.status = "REJECTED"
                            session.add(p)
                        session.add(t)
                    elif rstatus in ("APPROVED", "AI_PRE_APPROVED"):
                        t.status = "APPROVED"
                        if p:
                            p.status = "APPROVED"
                            session.add(p)
                        session.add(t)
                    elif rstatus == "PENDING_REVIEW":
                        t.status = "SUBMITTED"
                        if p:
                            p.status = "SUBMITTED"
                            session.add(p)
            except Exception as remote_err:
                print(f"Warning: remote status check for {t.id} failed: {remote_err}")

        # Fallback consistency check for completed tasks
        if t.status == "PENDING" and t.result_data:
            t.status = "COMPLETED"
            t.progress = 100
            session.add(t)

    session.commit()
    all_tasks = task_repo.get_all()
    out = []
    for t in all_tasks:
        res_obj = None
        if t.result_data:
            try:
                res_obj = json.loads(t.result_data) if isinstance(t.result_data, str) else t.result_data
            except Exception:
                res_obj = None
        out.append({
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "task_type": t.task_type,
            "status": t.status,
            "progress": t.progress,
            "logs": t.logs or "",
            "result": res_obj,
            "created_at": t.created_at,
            "updated_at": t.updated_at
        })
    return out


def ensure_linked_law_task_exists(task_id: str, session: Session) -> Optional[LocalTask]:
    task_repo = TaskRepository(session)
    t = task_repo.get_by_id(task_id)
    if t and t.title and not t.title.isalnum() and not t.title.startswith("535E") and not t.title.startswith("4812"):
        return t

    # Search completed or in-progress local tasks for exact law title & URN
    title = None
    all_local_tasks = task_repo.get_all()
    for ot in all_local_tasks:
        if ot.result_data:
            try:
                data = json.loads(ot.result_data) if isinstance(ot.result_data, str) else ot.result_data
                for law in data.get("linked_laws", []):
                    if law.get("id") == task_id or law.get("task_id") == task_id:
                        title = law.get("title")
                        break
            except Exception:
                pass
        if title:
            break

    if not title:
        title = task_id.replace("task-law-", "").replace("task-", "").replace("-", " ").title()

    if t:
        t.title = title
        t.description = f"Scaricamento e parsing per {title}"
        task_repo.save(t)
        return t

    new_task = LocalTask(
        id=task_id,
        title=title,
        description=f"Scaricamento e parsing per {title}",
        task_type="DOWNLOAD_ARTICLES",
        status="PENDING",
        progress=0,
        logs="Attività attivata on-demand dal Client.\n"
    )
    task_repo.save(new_task)
    return new_task


@api_router.get("/tasks/{task_id}")
def get_task_detail(task_id: str, session: Session = Depends(get_session)):
    session.expire_all()
    task_repo = TaskRepository(session)
    proposal_repo = ProposalRepository(session)

    t = ensure_linked_law_task_exists(task_id, session)
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")
    
    # Parse result_data if available
    result_obj = None
    if t.result_data:
        try:
            result_obj = json.loads(t.result_data)
        except Exception:
            result_obj = t.result_data

    # System auto-parsing for linked laws if missing from result_data for any act
    if isinstance(result_obj, dict) and result_obj.get("articles") and not result_obj.get("linked_laws"):
        try:
            from services.normattiva_downloader import NormattivaDownloader
            downloader = NormattivaDownloader()
            linked_laws, audit = downloader.extract_linked_laws(
                t.id,
                t.title or "",
                result_obj.get("articles", []),
                result_obj.get("article_versions", []),
                result_obj.get("normative_changes", [])
            )
            if linked_laws:
                result_obj["linked_laws"] = linked_laws
                result_obj["linked_laws_audit"] = audit
                t.result_data = json.dumps(result_obj, ensure_ascii=False)
                session.add(t)
                session.commit()
        except Exception as e:
            print(f"Auto-enrichment error for {task_id}: {e}")

    p = proposal_repo.get_by_task_id(task_id)
    proposal_info = None
    if p:
        proposal_info = {
            "id": p.id,
            "title": p.title,
            "status": p.status,
            "server_proposal_id": p.server_proposal_id,
            "reason": p.reason,
            "updated_at": p.updated_at
        }

    return {
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "task_type": t.task_type,
        "status": t.status,
        "progress": t.progress,
        "logs": t.logs or "",
        "result": result_obj,
        "proposal": proposal_info,
        "created_at": t.created_at,
        "updated_at": t.updated_at
    }



@api_router.post("/tasks/{task_id}/run")
async def run_task(task_id: str, resume: bool = Query(True), session: Session = Depends(get_session)):
    t = ensure_linked_law_task_exists(task_id, session)
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")

    now_str = datetime.now().strftime("%H:%M:%S")
    t.status = "IN_PROGRESS"
    t.updated_at = datetime.utcnow().isoformat()
    if not resume or not t.result_data:
        t.progress = 0
        t.result_data = None
        t.logs = f"[{now_str}] 🚀 Avvio nuova esecuzione per {t.title}...\n"
    else:
        t.logs = (t.logs or "") + f"[{now_str}] 🔄 Ripresa acquisizione in corso per {t.title}...\n"
    session.add(t)
    session.commit()

    # Run task step-by-step asynchronously with its own DB sessions
    asyncio.create_task(TaskRunnerService.execute_task_with_progress(task_id, resume=resume))
    action_str = "riavviata dal punto di blocco" if resume and t.result_data else "avviata"
    return {"status": "started", "message": f"Attività '{t.title}' {action_str} in background.", "task_id": task_id}

@api_router.post("/tasks/{task_id}/resume")
async def resume_task(task_id: str, session: Session = Depends(get_session)):
    return await run_task(task_id=task_id, resume=True, session=session)

@api_router.post("/tasks/{task_id}/reset")
async def reset_task(task_id: str, session: Session = Depends(get_session)):
    task_repo = TaskRepository(session)
    t = task_repo.get_by_id(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")
    t.status = "PENDING"
    t.progress = 0
    t.result_data = None
    t.logs = "⚠️ Task resettato con successo. Fai clic su 'Esegui' per riavviare l'acquisizione.\n"
    session.add(t)
    session.commit()
    return {"message": f"Task {task_id} resettato con successo", "task_id": task_id}

@api_router.post("/tasks/reset-all-stale")
async def reset_all_stale(session: Session = Depends(get_session)):
    tasks = session.exec(select(LocalTask).where(LocalTask.status.in_(["IN_PROGRESS", "STALE"]))).all()
    count = 0
    for t in tasks:
        t.status = "PENDING"
        t.progress = 0
        t.result_data = None
        t.logs = "⚠️ Task sbloccato. Fai clic su 'Esegui' per riavviare.\n"
        session.add(t)
        count += 1
    session.commit()
    return {"message": f"Resettati {count} task bloccati", "reset_count": count}


@api_router.post("/tasks/{task_id}/submit")
async def submit_task_as_proposal(task_id: str, token: Optional[str] = Query(None), session: Session = Depends(get_session)):
    task_repo = TaskRepository(session)
    settings_repo = SettingsRepository(session)
    proposal_repo = ProposalRepository(session)

    t = task_repo.get_by_id(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")

    if t.status not in ("COMPLETED", "SUBMITTED"):
        raise HTTPException(status_code=400, detail="Il task deve essere completato prima di poter essere sottomesso al server Civitas.")

    s = settings_repo.get()
    effective_token = token or s.user_token

    if not effective_token:
        raise HTTPException(
            status_code=401,
            detail="Autenticazione richiesta per sottomettere al server Civitas. Inserisci il tuo Token Utente nelle Impostazioni o nella modale di sottomissione."
        )

    # Save token into LocalSettings so workspace status switches to Authenticated
    if token:
        s = settings_repo.update_auth_token(token)

    target_url = s.target_civitas_url or "http://localhost:8030"

    # Build proposal payload
    patch_content = t.result_data or json.dumps({"task_id": t.id, "title": t.title, "articles_count": 0})
    parsed_result = json.loads(patch_content) if isinstance(patch_content, str) else patch_content
    target_act_id = parsed_result.get("parent_act_pub_id") or task_id
    
    # Check if a proposal for this exact task already exists
    p = proposal_repo.get_by_task_id(task_id)
    if not p:
        p = LocalProposal(
            id=f"prop-{task_id}",
            title=f"Proposta Normativa: {t.title}",
            target_type="LEGAL_ACT",
            target_id=target_act_id,
            reason=f"Estrazione ed elaborazione strutturata degli articoli per {t.title}",
            patch_json=patch_content,
            status="DRAFT"
        )
        proposal_repo.save(p)
    else:
        p.patch_json = patch_content
        p.target_id = target_act_id
        p.target_type = "LEGAL_ACT"
        p.title = f"Proposta Normativa: {t.title}"
        proposal_repo.save(p)


    payload = {
        "title": p.title,
        "target_type": p.target_type,
        "target_id": p.target_id,
        "reason": p.reason,
        "patch_json": p.patch_json
    }

    # Submit to civitas_backend with user token
    res = await CivitasServerClient.submit_proposal(target_url, effective_token, payload)
    
    if res.get("success"):
        server_id = str(res.get("data", {}).get("id", f"PROP-SERVER-{uuid.uuid4().hex[:6]}"))
        p.status = "SUBMITTED"
        p.server_proposal_id = server_id
        t.status = "SUBMITTED"
        session.add(p)
        session.add(t)
        session.commit()
        return {
            "success": True,
            "message": f"Proposta sottomessa con successo al server Civitas! (Server ID: {server_id})",
            "proposal_id": p.id,
            "server_proposal_id": server_id
        }

    err_msg = str(res.get("error", ""))
    if "401" in err_msg or "403" in err_msg or "Chiave API" in err_msg or "Token" in err_msg or "Unauthorized" in err_msg:
        if s:
            s.user_token = None
            session.add(s)
            session.commit()
        raise HTTPException(
            status_code=401,
            detail="Chiave API o Token utente non valido o revocato dal server. Sei stato disconnesso."
        )

    raise HTTPException(status_code=400, detail=f"Errore durante l'invio al server Civitas: {err_msg}")





# Prompts endpoints
@api_router.get("/prompts")
async def list_prompts():
    prompts_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "civitas_engine", "init", "prompts"))
    prompts = []
    if os.path.exists(prompts_dir):
        import yaml
        for filename in sorted(os.listdir(prompts_dir)):
            if filename.endswith(".yaml") or filename.endswith(".yml"):
                filepath = os.path.join(prompts_dir, filename)
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        data = yaml.safe_load(f)
                        if isinstance(data, dict):
                            p_name = data.get("name", filename.replace(".yaml", "").replace(".yml", ""))
                            p_version = data.get("version", "v1")
                            p_id = f"{p_name}-{p_version}"
                            p_desc = data.get("description", "")
                            p_system = data.get("system_prompt", data.get("template", ""))
                            prompts.append({
                                "id": p_id,
                                "name": p_name.replace("-", " ").title(),
                                "raw_name": p_name,
                                "version": p_version,
                                "description": p_desc,
                                "template": p_system,
                                "system_prompt": p_system
                            })
                except Exception as e:
                    print(f"Error loading prompt file {filename}: {e}")

    return prompts


# Proposals endpoints (Guest & Auth)
@api_router.get("/proposals")
def list_proposals(session: Session = Depends(get_session)):
    proposal_repo = ProposalRepository(session)
    return proposal_repo.get_all()

@api_router.post("/proposals")
def create_or_update_proposal(data: ProposalCreateSchema, proposal_id: Optional[str] = None, session: Session = Depends(get_session)):
    proposal_repo = ProposalRepository(session)
    if proposal_id:
        p = proposal_repo.get_by_id(proposal_id)
        if not p:
            raise HTTPException(status_code=404, detail="Proposta non trovata")
    else:
        p = LocalProposal(id=f"prop-loc-{uuid.uuid4().hex[:8]}")
    
    p.title = data.title
    p.target_type = data.target_type
    p.target_id = data.target_id
    p.reason = data.reason
    p.patch_json = data.patch_json
    p.status = "DRAFT"
    
    return proposal_repo.save(p)

@api_router.post("/proposals/{proposal_id}/submit")
async def submit_proposal(proposal_id: str, token: Optional[str] = None, session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    proposal_repo = ProposalRepository(session)

    s = settings_repo.get()
    effective_token = token or s.user_token
    
    if not effective_token:
        raise HTTPException(
            status_code=401,
            detail="Autenticazione richiesta per inviare la proposta a Civitas. Inserisci il token utente nelle impostazioni o nella richiesta."
        )

    p = proposal_repo.get_by_id(proposal_id)
    if not p:
        raise HTTPException(status_code=404, detail="Proposta non trovata")

    target_url = s.target_civitas_url or "http://localhost:8030"

    payload = {
        "title": p.title,
        "target_type": p.target_type,
        "target_id": p.target_id,
        "reason": p.reason,
        "patch_json": p.patch_json
    }

    res = await CivitasServerClient.submit_proposal(target_url, effective_token, payload)
    if res.get("success"):
        p.status = "SUBMITTED"
        p.server_proposal_id = str(res.get("data", {}).get("id", "PROPOSAL-SUBMITTED"))
        proposal_repo.save(p)
        return {"status": "success", "proposal": p, "response": res["data"]}
    else:
        raise HTTPException(status_code=400, detail=f"Errore sottomissione server Civitas: {res.get('error')}")

# Ollama endpoints
@api_router.get("/ollama/status")
async def get_ollama_status(session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = s.ollama_url or "http://localhost:11434"
    return await OllamaService.check_status(ollama_url)

@api_router.get("/ollama/benchmark")
def get_ollama_benchmark():
    return OllamaService.get_hardware_benchmark()

@api_router.get("/ollama/models")
async def get_ollama_models(session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = s.ollama_url or "http://localhost:11434"
    return await OllamaService.list_models(ollama_url)

@api_router.get("/ollama/catalog")
async def get_ollama_catalog(session: Session = Depends(get_session)):
    """Returns curated catalog of popular Ollama models with installed status."""
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = s.ollama_url or "http://localhost:11434"
    status = await OllamaService.check_status(ollama_url)
    installed = status.get("models", [])
    return OllamaService.get_model_catalog(installed)

@api_router.post("/ollama/pull")
async def pull_ollama_model(data: OllamaPullSchema, session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = s.ollama_url or "http://localhost:11434"
    res = await OllamaService.pull_model(ollama_url, data.model_name)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@api_router.post("/ollama/chat")
async def chat_ollama_model(data: OllamaChatSchema, session: Session = Depends(get_session)):
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = s.ollama_url or "http://localhost:11434"
    res = await OllamaService.generate_chat(ollama_url, data.model, data.prompt, data.system_prompt)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@api_router.post("/verify-abrogation-llm")
async def verify_abrogation_llm(data: AbrogationVerifySchema, session: Session = Depends(get_session)):
    """
    Double-check con modello Ollama dell'abrogazione e legge collegata per un determinato articolo.
    """
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = (s.ollama_url or "http://localhost:11434").rstrip("/")

    # Check status of Ollama
    status = await OllamaService.check_status(ollama_url)
    if not status.get("active"):
        raise HTTPException(status_code=400, detail="Servizio Ollama non attivo o non raggiungibile su " + ollama_url)

    models = status.get("models", [])
    if not models:
        raise HTTPException(status_code=400, detail="Nessun modello Ollama installato. Scarica un modello dalla scheda AI / Ollama.")

    selected_model = data.model or models[0]

    # Load prompt template dynamically from civitas_engine/init/prompts/
    prompt_yaml_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "civitas_engine", "init", "prompts", "law-abrogation-verification-v1.yaml"))
    system_prompt = ""
    if os.path.exists(prompt_yaml_path):
        import yaml
        with open(prompt_yaml_path, "r", encoding="utf-8") as f:
            pdata = yaml.safe_load(f)
            system_prompt = pdata.get("system_prompt", "")

    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(data.task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato o dati non disponibili.")

    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
    act_title = task.title or data.task_id

    text_to_verify = data.text_to_verify or ""
    if not text_to_verify:
        target_num = data.target_article.replace("Art.", "").strip()
        matching_art_ids = set()

        for art in task_data.get("articles", []):
            a_num = str(art.get("numero", "")).strip()
            a_art = str(art.get("article", "")).strip()
            a_id = str(art.get("id", ""))
            if a_id == data.law_id or a_art == data.target_article or a_num == target_num or data.target_article in a_art:
                matching_art_ids.add(a_id)
                if art.get("text"):
                    text_to_verify += f"\nTesto Articolo: {art.get('text')}"

        for ver in task_data.get("article_versions", []):
            v_art_id = str(ver.get("article_id", ""))
            v_src_art = str(ver.get("source_article", ""))
            if v_art_id in matching_art_ids or data.target_article in v_src_art or (target_num and target_num in v_src_art):
                text_to_verify += f"\nVersione ({ver.get('version_label')}): {ver.get('text', '')}"

    formatted_prompt = f"Testo / Nota di Vigenza:\n\"{text_to_verify[:3500]}\"\n\nArticolo in esame: {data.target_article}\nTitolo dell'Atto: {act_title}"

    res = await OllamaService.generate_chat(
        ollama_url=ollama_url,
        model=selected_model,
        prompt=formatted_prompt,
        system_prompt=system_prompt or "Sei un assistente giuridico strutturato per Civitas. Restituisci esclusivamente un oggetto JSON valido."
    )

    if res.get("status") != "success":
        raise HTTPException(status_code=500, detail=f"Errore LLM: {res.get('message')}")

    raw_resp = res.get("response", "")
    parsed_json = {}
    try:
        m_json = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_resp, re.DOTALL)
        if m_json:
            parsed_json = json.loads(m_json.group(1))
        else:
            parsed_json = json.loads(raw_resp)
    except Exception:
        parsed_json = {
            "explanation": raw_resp,
            "confidence": "MEDIUM"
        }

    # Update article, version, and linked laws with LLM verification info
    target_num = data.target_article.replace("Art.", "").strip()
    for art in task_data.get("articles", []):
        a_num = str(art.get("numero", "")).strip()
        a_art = str(art.get("article", "")).strip()
        if art.get("id") == data.law_id or a_art == data.target_article or a_num == target_num or data.target_article in a_art:
            art["identification_method"] = "OLLAMA_LLM_VERIFIED"
            art["identification_label"] = f"Verificato con LLM Ollama ({selected_model})"
            art["llm_verification"] = parsed_json

    for ver in task_data.get("article_versions", []):
        v_art_id = str(ver.get("article_id", ""))
        v_src_art = str(ver.get("source_article", ""))
        if v_art_id == data.law_id or data.target_article in v_src_art or (target_num and target_num in v_src_art):
            ver["identification_method"] = "OLLAMA_LLM_VERIFIED"
            ver["identification_label"] = f"Verificato con LLM Ollama ({selected_model})"
            ver["llm_verification"] = parsed_json

    for law in task_data.get("linked_laws", []):
        if law.get("id") == data.law_id or law.get("task_id") == data.law_id:
            law["identification_method"] = "OLLAMA_LLM_VERIFIED"
            law["identification_label"] = f"Verificato con LLM Ollama ({selected_model})"
            law["llm_verification"] = parsed_json
            for ver in law.get("target_versions", []):
                if ver.get("article") == data.target_article:
                    ver["identification_method"] = "OLLAMA_LLM_VERIFIED"
                    ver["identification_label"] = f"Verificato con LLM Ollama ({selected_model})"
                    ver["llm_verification"] = parsed_json

    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)

    return {
        "status": "success",
        "model": selected_model,
        "verification": parsed_json,
        "raw_response": raw_resp
    }

@api_router.post("/extract-references-llm")
async def extract_references_llm(data: NormativeReferencesExtractSchema, session: Session = Depends(get_session)):
    """
    Estrazione con modello Ollama dei rinvii normativi e citazioni usando il prompt ufficiale legal-normative-references-extraction-v1.yaml
    """
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = (s.ollama_url or "http://localhost:11434").rstrip("/")

    status = await OllamaService.check_status(ollama_url)
    if not status.get("active"):
        raise HTTPException(status_code=400, detail="Servizio Ollama non attivo su " + ollama_url)

    models = status.get("models", [])
    if not models:
        raise HTTPException(status_code=400, detail="Nessun modello Ollama disponibile.")

    selected_model = data.model or models[0]

    # Load official YAML prompt v1
    prompt_yaml_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "civitas_engine", "init", "prompts", "normative-relation-extraction-v1.yaml"))
    system_prompt = ""
    if os.path.exists(prompt_yaml_path):
        import yaml
        with open(prompt_yaml_path, "r", encoding="utf-8") as f:
            pdata = yaml.safe_load(f)
            system_prompt = pdata.get("system_prompt", "")

    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(data.task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato.")

    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data

    text_to_analyze = data.text_to_analyze or ""
    if not text_to_analyze:
        for art in task_data.get("articles", []):
            if data.target_article and (data.target_article in str(art.get("article", "")) or data.target_article in str(art.get("numero", ""))):
                text_to_analyze += f"\n{art.get('article')}: {art.get('text')}"
        if not text_to_analyze:
            for art in task_data.get("articles", [])[:10]:
                text_to_analyze += f"\n{art.get('article')}: {art.get('text')}"

    res = await OllamaService.generate_chat(
        ollama_url=ollama_url,
        model=selected_model,
        prompt=f"Testo Normativo da analizzare:\n\"{text_to_analyze[:3500]}\"",
        system_prompt=system_prompt or "Sei un assistente per l'estrazione di rinvii normativi. Restituisci JSON."
    )

    if res.get("status") != "success":
        raise HTTPException(status_code=500, detail=f"Errore LLM: {res.get('message')}")

    raw_resp = res.get("response", "")
    parsed_json = {}
    try:
        m_json = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_resp, re.DOTALL)
        if m_json:
            parsed_json = json.loads(m_json.group(1))
        else:
            parsed_json = json.loads(raw_resp)
    except Exception:
        parsed_json = {"references": [], "raw": raw_resp}

    task_data.setdefault("normative_references", [])
    extracted_refs = parsed_json.get("references", [])
    for ref in extracted_refs:
        ref["identification_method"] = "OLLAMA_LLM_EXTRACTED"
        ref["identification_label"] = f"Estratto con Ollama ({selected_model})"
        task_data["normative_references"].append(ref)

    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)

    return {
        "status": "success",
        "model": selected_model,
        "references": extracted_refs,
        "raw_response": raw_resp
    }

@api_router.post("/extract-normative-relations-llm")
async def extract_normative_relations_llm(data: NormativeReferencesExtractSchema, session: Session = Depends(get_session)):
    """
    Estrazione formale con la tassonomia a 5 famiglie (REFERENCE, APPLICATION, PRECEDENCE, CONDITION, AMENDMENT)
    usando il prompt ufficiale normative-relation-extraction-v1.yaml
    """
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    ollama_url = (s.ollama_url or "http://localhost:11434").rstrip("/")

    status = await OllamaService.check_status(ollama_url)
    if not status.get("active"):
        raise HTTPException(status_code=400, detail="Servizio Ollama non attivo su " + ollama_url)

    models = status.get("models", [])
    if not models:
        raise HTTPException(status_code=400, detail="Nessun modello Ollama disponibile.")

    selected_model = data.model or models[0]

    # Load official YAML prompt v1
    prompt_yaml_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "civitas_engine", "init", "prompts", "normative-relation-extraction-v1.yaml"))
    system_prompt = ""
    if os.path.exists(prompt_yaml_path):
        import yaml
        with open(prompt_yaml_path, "r", encoding="utf-8") as f:
            pdata = yaml.safe_load(f)
            system_prompt = pdata.get("system_prompt", "")

    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(data.task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato.")

    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data

    text_to_analyze = data.text_to_analyze or ""
    if not text_to_analyze:
        for art in task_data.get("articles", []):
            if data.target_article and (data.target_article in str(art.get("article", "")) or data.target_article in str(art.get("numero", ""))):
                text_to_analyze += f"\n{art.get('article')}: {art.get('text')}"
        if not text_to_analyze:
            for art in task_data.get("articles", [])[:5]:
                text_to_analyze += f"\n{art.get('article')}: {art.get('text')}"

    res = await OllamaService.generate_chat(
        ollama_url=ollama_url,
        model=selected_model,
        prompt=f"Testo Disposizione Normativa da analizzare:\n\"{text_to_analyze[:3500]}\"",
        system_prompt=system_prompt
    )

    if res.get("status") != "success":
        raise HTTPException(status_code=500, detail=f"Errore LLM: {res.get('message')}")

    raw_resp = res.get("response", "")
    parsed_json = {}
    try:
        m_json = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_resp, re.DOTALL)
        if m_json:
            parsed_json = json.loads(m_json.group(1))
        else:
            parsed_json = json.loads(raw_resp)
    except Exception:
        parsed_json = {"relations": [], "raw": raw_resp}

    task_data.setdefault("normative_relations", [])
    extracted_rels = parsed_json.get("relations", [])
    for rel in extracted_rels:
        rel["source_article"] = data.target_article
        rel["identification_method"] = "OLLAMA_LLM_EXTRACTED"
        rel["identification_label"] = f"Estratto con Ollama ({selected_model})"
        task_data["normative_relations"].append(rel)

    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)

    return {
        "status": "success",
        "model": selected_model,
        "relations": extracted_rels,
        "raw_response": raw_resp
    }


import os
import re
import uuid
import json
import asyncio
from datetime import datetime, timezone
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
    default_ollama_model: Optional[str] = None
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
    only_regex: Optional[bool] = False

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
    if data.default_ollama_model is not None:
        s.default_ollama_model = data.default_ollama_model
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
        else:
            _check_stale_task(t, session)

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


def _check_stale_task(t: LocalTask, session: Session) -> bool:
    if t and t.status == "IN_PROGRESS" and t.updated_at:
        try:
            upd_str = t.updated_at.replace("Z", "+00:00")
            upd_dt = datetime.fromisoformat(upd_str)
            if upd_dt.tzinfo is None:
                upd_dt = upd_dt.replace(tzinfo=timezone.utc)
            now_dt = datetime.now(timezone.utc)
            if (now_dt - upd_dt).total_seconds() > 600:
                t.status = "STALE"
                t.logs = (t.logs or "") + f"\n⚠️ [STALE AUTOMATICO] Nessun aggiornamento dal server di origine da oltre 10 minuti. Attività sbloccata come STALE.\n"
                session.add(t)
                session.commit()
                return True
        except Exception as err:
            print(f"Error checking stale status: {err}")
    return False

@api_router.get("/tasks/{task_id}")
def get_task_detail(task_id: str, session: Session = Depends(get_session)):
    session.expire_all()
    task_repo = TaskRepository(session)
    proposal_repo = ProposalRepository(session)

    t = ensure_linked_law_task_exists(task_id, session)
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")

    _check_stale_task(t, session)
    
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
        m_json = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", raw_resp, re.DOTALL)
        if m_json:
            parsed_json = json.loads(m_json.group(1))
        else:
            m_brace = re.search(r"(\{[\s\S]*\})", raw_resp, re.DOTALL)
            if m_brace:
                parsed_json = json.loads(m_brace.group(1))
            else:
                parsed_json = json.loads(raw_resp)
    except Exception:
        parsed_json = {
            "explanation": raw_resp,
            "confidence": 0.5
        }

    # Sanitize repealing_source_article if LLM returned "Art. 73 (ipotesi)" or non-explicit strings
    src_art = parsed_json.get("repealing_source_article")
    if src_art and isinstance(src_art, str):
        if "ipotesi" in src_art.lower() or "presunto" in src_art.lower() or "non disponibile" in src_art.lower() or "sconosciuto" in src_art.lower():
            clean_art = re.sub(r"\s*\(.*?\)", "", src_art).strip()
            if not clean_art or not re.search(r"\d", clean_art):
                parsed_json["repealing_source_article"] = None
            else:
                parsed_json["repealing_source_article"] = clean_art

    # Register target article as analyzed with LLM so heuristic candidates are cleared
    analyzed_llm = set(task_data.get("analyzed_articles_llm", []))
    analyzed_llm.add(data.target_article)
    task_data["analyzed_articles_llm"] = list(analyzed_llm)

    # Update article, version, and linked laws with LLM verification info
    target_num = data.target_article.replace("Art.", "").strip()
    for art in task_data.get("articles", []):
        a_num = str(art.get("numero", "")).strip()
        a_art = str(art.get("article", "")).strip()
        if art.get("id") == data.law_id or a_art == data.target_article or a_num == target_num or data.target_article in a_art:
            art["identification_method"] = "OLLAMA_LLM_VERIFIED"
            art["identification_label"] = f"Verificato con AI Engine ({selected_model})"
            art["llm_verification"] = parsed_json

    for ver in task_data.get("article_versions", []):
        v_art_id = str(ver.get("article_id", ""))
        v_src_art = str(ver.get("source_article", ""))
        if v_art_id == data.law_id or data.target_article in v_src_art or (target_num and target_num in v_src_art):
            ver["identification_method"] = "OLLAMA_LLM_VERIFIED"
            ver["identification_label"] = f"Verificato con AI Engine ({selected_model})"
            ver["llm_verification"] = parsed_json

    for law in task_data.get("linked_laws", []):
        if law.get("id") == data.law_id or law.get("task_id") == data.law_id:
            law["identification_method"] = "OLLAMA_LLM_VERIFIED"
            law["identification_label"] = f"Verificato con AI Engine ({selected_model})"
            law["llm_verification"] = parsed_json
            for ver in law.get("target_versions", []):
                if ver.get("article") == data.target_article:
                    ver["identification_method"] = "OLLAMA_LLM_VERIFIED"
                    ver["identification_label"] = f"Verificato con AI Engine ({selected_model})"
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
        system_prompt=system_prompt or None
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

import time

def _process_llm_relations_background(task_id: str, target_article: str, text_to_analyze: str, selected_model: str, ollama_url: str, system_prompt: str):
    try:
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        res = None
        try:
            res = loop.run_until_complete(asyncio.wait_for(
                OllamaService.generate_chat(
                    ollama_url=ollama_url,
                    model=selected_model,
                    prompt=f"Testo Disposizione Normativa da analizzare:\n\"{text_to_analyze[:3500]}\"",
                    system_prompt=system_prompt
                ),
                timeout=180.0
            ))
        except Exception as ex:
            res = {"status": "error", "message": f"Timeout 180s per {target_article}: {ex}"}
        
        from db.database import engine
        from db.models import LocalTask
        from sqlmodel import Session, select
        with Session(engine) as session:
            task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            if not task or not task.result_data:
                return
            
            task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
            active_jobs = task_data.setdefault("active_llm_jobs", {})
            
            if res.get("status") == "success":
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
                
                extracted_rels = parsed_json.get("relations", [])

                # 1. Registra l'articolo tra quelli analizzati con LLM
                analyzed_llm = set(task_data.get("analyzed_articles_llm", []))
                analyzed_llm.add(target_article)
                task_data["analyzed_articles_llm"] = list(analyzed_llm)

                # 2. Estrazione riferimenti alla legge ed articolo abrogante
                m_law = re.search(r"dalla\s+(l\.\s*\d+[\w\s\.\,]*n\.\s*\d+)", text_to_analyze or "", re.IGNORECASE)
                m_art_target = re.search(r"(?:art\.\s*|articolo\s+)(\d+[\w\-]*)", text_to_analyze or "", re.IGNORECASE)
                law_info = m_law.group(1) if m_law else None
                art_target_info = f"Art. {m_art_target.group(1)}" if m_art_target and f"Art. {m_art_target.group(1)}" != target_article else None

                law_target_full = ""
                if art_target_info and law_info:
                    law_target_full = f"{art_target_info}, {law_info}"
                elif law_info:
                    law_target_full = law_info
                elif art_target_info:
                    law_target_full = art_target_info
                else:
                    law_target_full = "Legge Abrogante"

                # 3. Se l'articolo e' abrogato nel testo o ha relazioni AMENDMENT/ABROGATION specifiche
                repeal_rels = [
                    r for r in extracted_rels 
                    if r.get("family") == "AMENDMENT" or "REPEAL" in str(r.get("type", "")).upper()
                ]
                text_upper = (text_to_analyze or "").upper()
                is_abstract_principle = "NON SONO ABROGATE" in text_upper or "ABROGAZIONE NON HA EFFETTO" in text_upper or "LEGGI ANTERIORI" in text_upper
                
                valid_repeal_rels = []
                for r in repeal_rels:
                    raw_t = str(r.get("target", {}).get("raw_text") or r.get("target_article") or "").lower()
                    if not any(gen in raw_t for gen in ["leggi anteriori", "leggi precedenti", "leggi posteriori", "norme generali", "altre leggi"]):
                        valid_repeal_rels.append(r)

                is_repealed_text = ("ABROGATO" in text_upper or len(valid_repeal_rels) > 0) and not is_abstract_principle

                abrogation_info = {
                    "detected": False,
                    "already_existed": False,
                    "repealing_law": law_target_full,
                    "enriched_article": False,
                    "message": ""
                }

                if is_repealed_text:
                    abrogation_info["detected"] = True
                    articles_list = task_data.get("articles", [])
                    for art in articles_list:
                        if art.get("article") == target_article or art.get("id") == target_article:
                            art["status"] = "REPEALED"
                            art["is_repealed"] = True
                            if law_target_full and law_target_full != "Legge Abrogante":
                                art["repealed_by"] = law_target_full
                                art["repealing_law"] = law_target_full
                                art["repealing_article"] = art_target_info

                    # Sincronizza ed arricchisci nella lista linked_laws (Tab Leggi Abroganti)
                    linked_laws = task_data.setdefault("linked_laws", [])
                    law_title_match = law_info or law_target_full
                    existing_law = None
                    for l in linked_laws:
                        if law_title_match and (law_title_match.upper() in str(l.get("title", "")).upper() or str(l.get("title", "")).upper() in law_title_match.upper()):
                            existing_law = l
                            break

                    if existing_law:
                        abrogation_info["already_existed"] = True
                        target_arts = existing_law.setdefault("target_articles", [])
                        if target_article not in target_arts:
                            target_arts.append(target_article)
                            abrogation_info["enriched_article"] = True
                            abrogation_info["message"] = f"📌 L'abrogazione era già presente nella scheda Leggi Abroganti per '{existing_law.get('title')}' ed è stata arricchita con il collegamento a {target_article}."
                        else:
                            abrogation_info["message"] = f"📌 L'articolo {target_article} era già registrato e collegato alla legge abrogante '{existing_law.get('title')}' nella scheda Leggi Abroganti."
                    else:
                        abrogation_info["already_existed"] = False
                        new_law = {
                            "id": f"law-{target_article.lower().replace(' ', '')}-repeal",
                            "title": law_target_full if law_target_full != "Legge Abrogante" else "Legge Abrogante Speciale",
                            "link_type": "ABROGATION",
                            "reason": f"Abrogazione di {target_article}",
                            "target_article": target_article,
                            "target_articles": [target_article],
                            "source_law_article": art_target_info
                        }
                        linked_laws.append(new_law)
                        abrogation_info["message"] = f"⚡ Nuova abrogazione identificata! L'articolo {target_article} è stato contrassegnato come ABROGATO e registrato nella scheda Leggi Abroganti ({new_law['title']})."

                # Rimuovi le stime euristiche generiche per questo articolo
                task_data["normative_relations"] = [
                    r for r in task_data.get("normative_relations", [])
                    if r.get("source_article") != target_article
                ]

                # Tag all extracted relations and mark repeal ones as transferred to Leggi Abroganti
                for rel in extracted_rels:
                    rel["source_article"] = target_article
                    rel["identification_method"] = "OLLAMA_LLM_EXTRACTED"
                    rel["identification_label"] = f"Estratto con Ollama ({selected_model})"
                    
                    if rel.get("family") == "AMENDMENT" or "REPEAL" in str(rel.get("type", "")).upper():
                        rel["is_abrogated_transfer"] = True
                        rel["transfer_note"] = f"Abrogazione trasferita e registrata nella scheda Leggi Abroganti ({law_target_full})."

                    target_obj = rel.get("target") if isinstance(rel.get("target"), dict) else {}
                    provision_obj = target_obj.get("provision") if isinstance(target_obj.get("provision"), dict) else {}
                    if not provision_obj.get("article"):
                        ev_str = rel.get("source_evidence") if isinstance(rel.get("source_evidence"), str) else ""
                        evidence_text = ev_str + " " + str(text_to_analyze or "")
                        m_art = re.search(r"(?:dall['’]|della\s+|del\s+|all['’]|all\s+)?(?:art\.\s*|articolo\s+)(\d+[\w\-]*)", evidence_text, re.IGNORECASE)
                        if m_art:
                            found_target = f"Art. {m_art.group(1)}"
                            if found_target != target_article:
                                if not isinstance(rel.get("target"), dict):
                                    rel["target"] = {}
                                rel["target"]["provision"] = {"article": found_target}
                                rel["target"]["raw_text"] = f"Rinvio a {found_target}"
                    
                    task_data["normative_relations"].append(rel)
            
                # Deduplica rigorosamente l'array normative_relations
                unique_norm_rels = []
                seen_rel_keys = set()
                for r in task_data.get("normative_relations", []):
                    r_src = str(r.get("source_article", "")).strip().lower()
                    r_fam = str(r.get("family", "")).strip().upper()
                    r_target = str(r.get("target", {}).get("provision", {}).get("article") or r.get("target_article") or r.get("target", {}).get("raw_text") or "").strip().lower()
                    m_num = re.search(r"\b\d+[\w\-]*\b", r_target)
                    num_k = m_num.group(0) if m_num else r_target
                    rk = f"{r_src}|{r_fam}|{num_k}"
                    if rk not in seen_rel_keys:
                        seen_rel_keys.add(rk)
                        unique_norm_rels.append(r)
                task_data["normative_relations"] = unique_norm_rels
                task_data["normative_references"] = unique_norm_rels

                active_jobs[target_article] = {
                    "status": "COMPLETED",
                    "model": selected_model,
                    "completed_at": time.time(),
                    "relations": extracted_rels,
                    "abrogation_info": abrogation_info,
                    "raw_response": raw_resp
                }
            else:
                active_jobs[target_article] = {
                    "status": "ERROR",
                    "model": selected_model,
                    "error": res.get("message", "Errore durante l'elaborazione LLM")
                }
            
            task.result_data = json.dumps(task_data, ensure_ascii=False)
            session.add(task)
            session.commit()
    except Exception as exc:
        print(f"Background LLM extraction error for {target_article}: {exc}")


def _process_bulk_llm_relations_background(task_id: str, target_art_list: list, selected_model: str, ollama_url: str, system_prompt: str):
    try:
        import asyncio
        from db.database import engine
        from db.models import LocalTask
        from sqlmodel import Session, select
        from datetime import datetime, timezone

        CANCELLED_LLM_TASKS.discard(str(task_id))

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        total_count = len(target_art_list)
        if total_count == 0:
            return

        with Session(engine) as session:
            task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            if not task or not task.result_data:
                return
            task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
            # Robust mapping for article texts
            articles_map = {}
            for a in task_data.get("articles", []):
                art_val = a.get("text") or a.get("content") or a.get("body") or ""
                if a.get("article"):
                    articles_map[str(a.get("article")).strip().lower()] = art_val
                if a.get("id"):
                    articles_map[str(a.get("id")).strip().lower()] = art_val
                if a.get("numero"):
                    articles_map[f"art. {a.get('numero')}".lower()] = art_val

            active_jobs = task_data.setdefault("active_llm_jobs", {})
            active_jobs["bulk"] = {
                "status": "IN_PROGRESS",
                "model": selected_model,
                "current": 0,
                "total": total_count,
                "started_at": time.time()
            }

            now_str = datetime.now().strftime('%H:%M:%S')
            start_log = f"[{now_str}] 🤖 Avvio estrazione batch AI Engine ({selected_model}) su {total_count} articoli...\n"
            task.logs = (task.logs or "") + start_log
            task.result_data = json.dumps(task_data, ensure_ascii=False)
            task.updated_at = datetime.now(timezone.utc).isoformat()
            session.add(task)
            session.commit()

        for idx, art_name in enumerate(target_art_list, 1):
            if str(task_id) in CANCELLED_LLM_TASKS:
                print(f"Bulk LLM background loop cancelled for task {task_id}")
                break

            with Session(engine) as session:
                task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                if not task or not task.result_data:
                    break
                t_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
                b_job = t_data.get("active_llm_jobs", {}).get("bulk", {})
                if b_job.get("status") == "STOPPED":
                    print(f"Bulk LLM background loop stopped by user for task {task_id}")
                    break

            # Robust text retrieval
            art_text = articles_map.get(str(art_name).strip().lower(), "")
            if not art_text:
                for a in task_data.get("articles", []):
                    a_art = str(a.get("article", "")).lower()
                    a_num = str(a.get("numero", "")).lower()
                    t_target = str(art_name).lower()
                    if t_target in a_art or a_art in t_target or (a_num and a_num in t_target):
                        art_text = a.get("text") or a.get("content") or ""
                        break
            if not art_text:
                art_text = f"Disposizione normativa {art_name}"

            now_str = datetime.now().strftime('%H:%M:%S')
            art_log = f"[{now_str}] 🤖 AI Engine ({selected_model}): Analisi rinvii per {art_name} ({idx}/{total_count})...\n"
            with Session(engine) as session:
                task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                if task and task.result_data:
                    t_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
                    a_jobs = t_data.setdefault("active_llm_jobs", {})
                    a_jobs["bulk"] = {
                        "status": "IN_PROGRESS",
                        "model": selected_model,
                        "current": idx,
                        "total": total_count,
                        "current_article": art_name,
                        "started_at": a_jobs.get("bulk", {}).get("started_at", time.time()),
                        "last_updated_at": time.time()
                    }
                    task.logs = (task.logs or "") + art_log
                    task.result_data = json.dumps(t_data, ensure_ascii=False)
                    task.updated_at = datetime.now(timezone.utc).isoformat()
                    session.add(task)
                    session.commit()

            full_txt = f"{art_name}: {art_text}"
            res = None
            try:
                res = loop.run_until_complete(asyncio.wait_for(
                    OllamaService.generate_chat(
                        ollama_url=ollama_url,
                        model=selected_model,
                        prompt=f"Testo Disposizione Normativa da analizzare:\n\"{full_txt[:3500]}\"",
                        system_prompt=system_prompt
                    ),
                    timeout=45.0
                ))
            except Exception as ex:
                now_str = datetime.now().strftime('%H:%M:%S')
                err_msg = "Timeout 45s raggiunto" if isinstance(ex, asyncio.TimeoutError) else str(ex)
                timeout_log = f"[{now_str}] ⚠️ {err_msg} per {art_name}. Stato contrassegnato come STALE. Passaggio al successivo...\n"
                with Session(engine) as session:
                    task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                    if task and task.result_data:
                        t_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
                        a_jobs = t_data.setdefault("active_llm_jobs", {})
                        a_jobs["bulk"] = {
                            "status": "STALE",
                            "model": selected_model,
                            "current": idx,
                            "total": total_count,
                            "stale_article": art_name,
                            "last_updated_at": time.time()
                        }
                        task.logs = (task.logs or "") + timeout_log
                        task.result_data = json.dumps(t_data, ensure_ascii=False)
                        task.updated_at = datetime.now(timezone.utc).isoformat()
                        session.add(task)
                        session.commit()
                continue

            with Session(engine) as session:
                task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                if not task or not task.result_data:
                    continue
                task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data

                if res.get("status") == "success":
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

                    extracted_rels = parsed_json.get("relations", [])
                    existing_rels = task_data.get("normative_relations", [])
                    llm_articles = set(task_data.get("llm_analyzed_articles", []))
                    llm_articles.add(art_name)
                    task_data["llm_analyzed_articles"] = list(llm_articles)

                    updated_rels = [r for r in existing_rels if r.get("source_article") != art_name]
                    if extracted_rels:
                        for rel in extracted_rels:
                            rel["source_article"] = art_name
                            rel["identification_method"] = "OLLAMA_LLM_AUTO"
                            rel["identification_label"] = f"Estratto con AI Engine ({selected_model})"
                            
                            ev_lower = str(rel.get("source_evidence", "")).lower()
                            exp_lower = str(rel.get("explanation", "")).lower()
                            if "avvertenza" in ev_lower or "testo delle note" in ev_lower or "note all" in ev_lower or "avvertenza" in exp_lower:
                                rel["family"] = "DOCUMENTARY"
                                rel["type"] = "EDITORIAL_NOTE"
                                rel["is_normative"] = False
                                rel["identification_label"] = f"Avvertenza Editoriale ({selected_model})"
                                if not rel.get("explanation"):
                                    rel["explanation"] = "Riferimento contenuto in avvertenza o nota editoriale (privo di effetti normativi sulla disposizione)."

                            updated_rels.append(rel)
                    else:
                        art_existing = [r for r in existing_rels if r.get("source_article") == art_name]
                        if art_existing:
                            for rel in art_existing:
                                rel["is_unconfirmed_by_llm"] = True
                                rel["unconfirmed_note"] = f"L'AI non ha confermato rinvii con il modello {selected_model}. Puoi rianalizzarlo selezionando un altro modello."
                                rel["identification_method"] = "OLLAMA_LLM_EMPTY"
                                rel["identification_label"] = f"Nessun Riferimento Trovato ({selected_model})"
                                updated_rels.append(rel)
                        else:
                            updated_rels.append({
                                "source_article": art_name,
                                "family": "REFERENCE",
                                "type": "NO_RELATIONS_FOUND",
                                "object_kind": "EMPTY_AI_RESULT",
                                "source_evidence": f"Analisi AI completata ({selected_model})",
                                "target": {
                                    "raw_text": f"Nessun rinvio confermato dall'AI ({selected_model})",
                                    "provision": {"article": None}
                                },
                                "identification_method": "OLLAMA_LLM_EMPTY",
                                "identification_label": f"Nessun Riferimento Trovato ({selected_model})",
                                "explanation": f"L'AI non ha trovato riferimenti normativi per {art_name} con il modello {selected_model}. Puoi rianalizzarlo selezionando un altro modello."
                            })

                    task_data["normative_relations"] = updated_rels
                    task.result_data = json.dumps(task_data, ensure_ascii=False)
                    session.add(task)
                    session.commit()

        now_str = datetime.now().strftime('%H:%M:%S')
        final_log = f"[{now_str}] ✅ Estrazione relazioni con AI Engine ({selected_model}) completata per tutti i {total_count} articoli!\n"
        with Session(engine) as session:
            task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            if task and task.result_data:
                t_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
                a_jobs = t_data.setdefault("active_llm_jobs", {})
                a_jobs["bulk"] = {
                    "status": "COMPLETED",
                    "model": selected_model,
                    "completed_at": time.time()
                }
                task.logs = (task.logs or "") + final_log
                task.result_data = json.dumps(t_data, ensure_ascii=False)
                task.updated_at = datetime.now(timezone.utc).isoformat()
                session.add(task)
                session.commit()

    except Exception as e:
        print(f"Bulk LLM relations background exception: {e}")


CANCELLED_LLM_TASKS: set = set()

@api_router.post("/stop-llm-jobs")
def stop_llm_jobs(data: Dict[str, Any], session: Session = Depends(get_session)):
    task_id = data.get("task_id")
    if task_id:
        CANCELLED_LLM_TASKS.add(str(task_id))

    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(task_id)
    if task and task.result_data:
        task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
        active_jobs = task_data.setdefault("active_llm_jobs", {})
        active_jobs["bulk"] = {"status": "STOPPED", "stopped_at": time.time()}
        for k in list(active_jobs.keys()):
            if isinstance(active_jobs[k], dict):
                active_jobs[k]["status"] = "STOPPED"
        task_data["active_llm_jobs"] = active_jobs
        now_str = datetime.now().strftime('%H:%M:%S')
        task.logs = (task.logs or "") + f"[{now_str}] ⏹️ Analisi LLM interrotta dall'utente.\n"
        task.status = "COMPLETED"
        task.updated_at = datetime.now(timezone.utc).isoformat()
        task.result_data = json.dumps(task_data, ensure_ascii=False)
        task_repo.save(task)
    return {"status": "stopped"}


@api_router.post("/delete-normative-relation")
def delete_normative_relation(data: Dict[str, Any], session: Session = Depends(get_session)):
    task_id = data.get("task_id")
    source_article = data.get("source_article")
    target_raw = data.get("target_raw")
    
    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato.")
    
    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
    rels = task_data.get("normative_relations", [])
    
    new_rels = []
    for r in rels:
        r_src = r.get("source_article")
        r_tgt = r.get("target", {}).get("raw_text") or r.get("target_article") or r.get("target", {}).get("provision", {}).get("article")
        if r_src == source_article and (r_tgt == target_raw or data.get("delete_all_for_source")):
            continue
        new_rels.append(r)
        
    task_data["normative_relations"] = new_rels
    
    # Clear REPEALED status if all repeal relations for source_article were deleted
    if source_article:
        art_repeal_rels = [r for r in new_rels if r.get("source_article") == source_article and (r.get("family") == "AMENDMENT" or "REPEAL" in str(r.get("type", "")).upper())]
        if not art_repeal_rels:
            for a in task_data.get("articles", []):
                if a.get("article") == source_article or a.get("id") == source_article:
                    if a.get("status") == "REPEALED":
                        a["status"] = "VIGENTE"
                        a["is_repealed"] = False
                        a.pop("repealed_by", None)
                        a.pop("repealing_law", None)
                        
    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)
    return {"status": "success", "remaining_relations": len(new_rels)}


@api_router.post("/add-normative-relation")
def add_normative_relation(data: Dict[str, Any], session: Session = Depends(get_session)):
    task_id = data.get("task_id")
    source_article = data.get("source_article")
    target_text = data.get("target_text")
    family = data.get("family", "REFERENCE")
    evidence = data.get("evidence", "")
    
    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato.")
        
    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
    rels = task_data.setdefault("normative_relations", [])
    
    new_rel = {
        "source_article": source_article,
        "family": family,
        "type": "MANUAL",
        "object_kind": "REFERENCE",
        "source_evidence": evidence or target_text,
        "target": {
            "raw_text": target_text,
            "provision": {"article": target_text if "art" in target_text.lower() else None}
        },
        "identification_method": "USER_MANUAL",
        "identification_label": "Aggiunto Manualmente dall'Utente",
        "confidence_score": 100
    }
    rels.append(new_rel)
    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)
    return {"status": "success", "relation": new_rel}


@api_router.get("/task-article-llm-status")
def get_task_article_llm_status(
    task_id: str = Query(...),
    target_article: str = Query(...),
    session: Session = Depends(get_session)
):
    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(task_id)
    if not task or not task.result_data:
        return {"status": "IDLE"}
    
    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
    active_jobs = task_data.get("active_llm_jobs", {})
    job = active_jobs.get(target_article)
    if not job:
        return {"status": "IDLE"}
    
    if job.get("status") == "IN_PROGRESS":
        elapsed = round(time.time() - job.get("started_at", time.time()), 1)
        return {
            "status": "IN_PROGRESS",
            "model": job.get("model"),
            "elapsed": elapsed,
            "started_at": job.get("started_at")
        }
    
    return job

@api_router.post("/extract-normative-relations-llm")
async def extract_normative_relations_llm(
    data: NormativeReferencesExtractSchema,
    session: Session = Depends(get_session)
):
    """
    Estrazione formale con la tassonomia a 5 famiglie usando il prompt ufficiale normative-relation-extraction-v1.yaml
    Supporta esecuzione in batch e filtraggio per soli rinvii regex/non verificati.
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

    default_model = getattr(s, "default_ollama_model", None) or (models[0] if models else "llama3.1:latest")
    selected_model = data.model or (default_model if default_model in models else models[0])

    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(data.task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato.")

    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data

    # Load official YAML prompt v1
    prompt_yaml_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "civitas_engine", "init", "prompts", "normative-relation-extraction-v1.yaml"))
    system_prompt = ""
    if os.path.exists(prompt_yaml_path):
        import yaml
        with open(prompt_yaml_path, "r", encoding="utf-8") as f:
            pdata = yaml.safe_load(f)
            system_prompt = pdata.get("system_prompt", "")

    if data.target_article:
        active_jobs = task_data.setdefault("active_llm_jobs", {})
        existing_job = active_jobs.get(data.target_article, {})
        if existing_job.get("status") == "IN_PROGRESS":
            elapsed = round(time.time() - existing_job.get("started_at", time.time()), 1)
            if elapsed < 180:
                raise HTTPException(
                    status_code=409,
                    detail=f"Un'analisi con il modello '{existing_job.get('model')}' è già in corso per l'articolo {data.target_article} ({elapsed}s trascorsi)."
                )

        text_to_analyze = data.text_to_analyze or ""
        if not text_to_analyze:
            for art in task_data.get("articles", []):
                if data.target_article and (data.target_article in str(art.get("article", "")) or data.target_article in str(art.get("numero", ""))):
                    text_to_analyze += f"\n{art.get('article')}: {art.get('text')}"

        active_jobs[data.target_article] = {
            "status": "IN_PROGRESS",
            "model": selected_model,
            "started_at": time.time()
        }
        task.result_data = json.dumps(task_data, ensure_ascii=False)
        task_repo.save(task)

        import threading
        t = threading.Thread(
            target=_process_llm_relations_background,
            args=(data.task_id, data.target_article, text_to_analyze, selected_model, ollama_url, system_prompt),
            daemon=True
        )
        t.start()
        return {"status": "job_started", "article": data.target_article, "model": selected_model}

    # Bulk execution: Filter target articles according to only_regex mode
    all_rels = task_data.get("normative_relations", [])
    # Bulk execution: Collect all candidate articles (with heuristic references, candidate scores >= 0.5, or detected relations)
    cand_arts = set()
    for r in (task_data.get("normative_relations", []) or []) + (task_data.get("normative_references", []) or []):
        if isinstance(r, dict) and r.get("source_article"):
            cand_arts.add(r.get("source_article"))
    for a in (task_data.get("articles", []) or []):
        if isinstance(a, dict) and (a.get("candidate_score", 0.0) >= 0.5 or a.get("has_candidates") or a.get("article") in cand_arts):
            if a.get("article"):
                cand_arts.add(a.get("article"))

    target_art_list = [a.get("article") for a in task_data.get("articles", []) if a.get("article") in cand_arts]
    if not target_art_list:
        target_art_list = [a.get("article") for a in task_data.get("articles", [])]

    # Resume capability: Skip articles already fully processed by Ollama unless force=True or all are processed
    analyzed_llm = set(task_data.get("analyzed_articles_llm", []))
    unprocessed_art_list = [art for art in target_art_list if art not in analyzed_llm]
    if unprocessed_art_list:
        target_art_list = unprocessed_art_list
    else:
        # All candidate articles were already analyzed previously: reset list to re-analyze all candidate articles
        task_data["analyzed_articles_llm"] = []
        task.result_data = json.dumps(task_data, ensure_ascii=False)
        session.add(task)
        session.commit()

    import threading
    t = threading.Thread(
        target=_process_bulk_llm_relations_background,
        args=(data.task_id, target_art_list, selected_model, ollama_url, system_prompt),
        daemon=True
    )
    t.start()

    return {
        "status": "bulk_job_started",
        "articles_count": len(target_art_list),
        "target_articles": target_art_list,
        "model": selected_model,
        "mode": "regex_only" if data.only_regex else "all"
    }

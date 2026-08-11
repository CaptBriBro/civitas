import uuid
import json
import asyncio
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from pydantic import BaseModel

from db.database import get_session
from db.models import LocalSettings, LocalTask, LocalProposal, CachedPrompt
from services.ollama_service import OllamaService
from services.civitas_server_client import CivitasServerClient
from services.task_runner import TaskRunnerService

api_router = APIRouter()

# Schema models
class SettingsUpdateSchema(BaseModel):
    civitas_mode: Optional[str] = None
    civitas_dev_url: Optional[str] = None
    civitas_remote_url: Optional[str] = None
    ollama_url: Optional[str] = None
    user_token: Optional[str] = None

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

# Settings endpoints
@api_router.get("/settings")
def get_settings(session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    if not s:
        s = LocalSettings(id=1)
        session.add(s)
        session.commit()
    return s

@api_router.post("/settings")
def update_settings(data: SettingsUpdateSchema, session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    if not s:
        s = LocalSettings(id=1)
        session.add(s)
    
    if data.civitas_mode is not None:
        s.civitas_mode = data.civitas_mode
    if data.civitas_dev_url is not None:
        s.civitas_dev_url = data.civitas_dev_url
    if data.civitas_remote_url is not None:
        s.civitas_remote_url = data.civitas_remote_url
    if data.ollama_url is not None:
        s.ollama_url = data.ollama_url.rstrip("/")
    if data.user_token is not None:
        s.user_token = data.user_token
    
    session.add(s)
    session.commit()
    session.refresh(s)
    return s

# Server status endpoint
@api_router.get("/server/status")
async def get_server_status(session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    mode = s.civitas_mode if s else "dev"
    target_url = s.civitas_dev_url if mode == "dev" else s.civitas_remote_url if s else "http://localhost:8030/api/v1"

    status_res = await CivitasServerClient.test_connection(target_url)
    status_res["mode"] = mode

    user_info = None
    if s and s.user_token:
        user_info = await CivitasServerClient.fetch_user_profile(target_url, s.user_token)
        if not user_info:
            # Stored token is invalid or revoked -> clear it so user is logged out!
            s.user_token = None
            session.add(s)
            session.commit()
            status_res["has_token"] = False
        else:
            status_res["has_token"] = True
    else:
        status_res["has_token"] = False

    status_res["user"] = user_info
    return status_res



# Tasks endpoints
@api_router.get("/tasks")
async def list_tasks(session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    mode = s.civitas_mode if s else "dev"
    target_url = s.civitas_dev_url if mode == "dev" else s.civitas_remote_url

    # Sync server tasks if available
    server_tasks = await CivitasServerClient.fetch_official_tasks(target_url)
    if server_tasks:
        for st in server_tasks:
            tid = str(st.get("id"))
            existing = session.exec(select(LocalTask).where(LocalTask.id == tid)).first()
            title = f"Review Task {st.get('target_type')} ({st.get('target_id', '')})"
            desc = f"Attività di review e propagazione per il target {st.get('target_id')}"
            if existing:
                existing.status = st.get("status", existing.status)
                session.add(existing)
            else:
                session.add(LocalTask(
                    id=tid,
                    title=title,
                    description=desc,
                    task_type="REVIEW_PROPAGATION",
                    status=st.get("status", "PENDING"),
                    progress=100 if st.get("status") == "RESOLVED" else 0
                ))
    # Sync submitted proposals status with civitas_backend
    local_tasks = session.exec(select(LocalTask)).all()
    if not local_tasks:
        from db.database import init_db
        init_db()
        local_tasks = session.exec(select(LocalTask)).all()

    for t in local_tasks:

        p = session.exec(select(LocalProposal).where(LocalProposal.target_id == t.id)).first()
        if t.status in ("SUBMITTED", "REJECTED", "APPROVED") or (p and p.server_proposal_id):
            proposal_id = p.server_proposal_id if p else None
            remote_res = await CivitasServerClient.check_proposal_remote_status(target_url, proposal_id=proposal_id, target_id=t.id)

            if remote_res.get("exists") is False:
                # Proposal deleted on backend server -> reset local task to COMPLETED so user can resubmit!
                t.status = "COMPLETED"
                if p:
                    p.status = "DRAFT"
                    p.server_proposal_id = None
                    session.add(p)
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
                    session.add(t)

    session.commit()
    return session.exec(select(LocalTask)).all()


@api_router.get("/tasks/{task_id}")
def get_task_detail(task_id: str, session: Session = Depends(get_session)):
    t = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")
    
    # Parse result_data if available
    result_obj = None
    if t.result_data:
        try:
            result_obj = json.loads(t.result_data)
        except Exception:
            result_obj = t.result_data

    p = session.exec(select(LocalProposal).where(LocalProposal.target_id == task_id)).first()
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
async def run_task(task_id: str, session: Session = Depends(get_session)):
    t = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")

    # Run task step-by-step asynchronously with its own DB sessions
    asyncio.create_task(TaskRunnerService.execute_task_with_progress(task_id))
    
    return {"status": "started", "message": f"Attività '{t.title}' avviata in background.", "task_id": task_id}


@api_router.post("/tasks/{task_id}/submit")
async def submit_task_as_proposal(task_id: str, token: Optional[str] = Query(None), session: Session = Depends(get_session)):
    t = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task non trovato")

    if t.status not in ("COMPLETED", "SUBMITTED"):
        raise HTTPException(status_code=400, detail="Il task deve essere completato prima di poter essere sottomesso al server Civitas.")

    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    effective_token = token or (s.user_token if s else None)

    if not effective_token:
        raise HTTPException(
            status_code=401,
            detail="Autenticazione richiesta per sottomettere al server Civitas. Inserisci il tuo Token Utente nelle Impostazioni o nella modale di sottomissione."
        )

    # Save token into LocalSettings so workspace status switches to Authenticated
    if token and s:
        s.user_token = token
        session.add(s)
        session.commit()


    mode = s.civitas_mode if s else "dev"
    target_url = s.civitas_dev_url if mode == "dev" else (s.civitas_remote_url if s else "http://localhost:8030/api/v1")

    # Build proposal payload
    patch_content = t.result_data or json.dumps({"task_id": t.id, "title": t.title, "articles_count": 0})
    
    # Check if a proposal for this task already exists
    p = session.exec(select(LocalProposal).where(LocalProposal.target_id == task_id)).first()
    if not p:
        p = LocalProposal(
            id=f"prop-{task_id}",
            title=f"Proposta Normativa: {t.title}",
            target_type="LEGAL_RULE",
            target_id=task_id,
            reason=f"Estrazione ed elaborazione strutturata degli articoli per {t.title}",
            patch_json=patch_content,
            status="DRAFT"
        )
        session.add(p)
        session.commit()
        session.refresh(p)
    else:
        p.patch_json = patch_content
        p.title = f"Proposta Normativa: {t.title}"
        session.add(p)
        session.commit()
        session.refresh(p)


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
async def list_prompts(session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    mode = s.civitas_mode if s else "dev"
    target_url = s.civitas_dev_url if mode == "dev" else s.civitas_remote_url

    # Try fetching official prompts from civitas_backend server
    server_prompts = await CivitasServerClient.fetch_official_prompts(target_url)
    if server_prompts:
        for sp in server_prompts:
            prompt_id = sp.get("key", sp.get("id"))
            if not prompt_id:
                continue
            existing = session.exec(select(CachedPrompt).where(CachedPrompt.id == prompt_id)).first()
            if existing:
                existing.name = sp.get("name", existing.name)
                existing.description = sp.get("description", existing.description)
                existing.template = sp.get("template", existing.template)
                existing.version = sp.get("version", existing.version)
                session.add(existing)
            else:
                session.add(CachedPrompt(
                    id=prompt_id,
                    name=sp.get("name", prompt_id),
                    description=sp.get("description", ""),
                    template=sp.get("template", ""),
                    version=sp.get("version", "1.0.0")
                ))
        session.commit()

    return session.exec(select(CachedPrompt)).all()


# Proposals endpoints (Guest & Auth)
@api_router.get("/proposals")
def list_proposals(session: Session = Depends(get_session)):
    return session.exec(select(LocalProposal)).all()

@api_router.post("/proposals")
def create_or_update_proposal(data: ProposalCreateSchema, proposal_id: Optional[str] = None, session: Session = Depends(get_session)):
    if proposal_id:
        p = session.exec(select(LocalProposal).where(LocalProposal.id == proposal_id)).first()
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
    
    session.add(p)
    session.commit()
    session.refresh(p)
    return p

@api_router.post("/proposals/{proposal_id}/submit")
async def submit_proposal(proposal_id: str, token: Optional[str] = None, session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    effective_token = token or (s.user_token if s else None)
    
    if not effective_token:
        raise HTTPException(
            status_code=401,
            detail="Autenticazione richiesta per inviare la proposta a Civitas. Inserisci il token utente nelle impostazioni o nella richiesta."
        )

    p = session.exec(select(LocalProposal).where(LocalProposal.id == proposal_id)).first()
    if not p:
        raise HTTPException(status_code=404, detail="Proposta non trovata")

    mode = s.civitas_mode if s else "dev"
    target_url = s.civitas_dev_url if mode == "dev" else s.civitas_remote_url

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
        session.add(p)
        session.commit()
        session.refresh(p)
        return {"status": "success", "proposal": p, "response": res["data"]}
    else:
        raise HTTPException(status_code=400, detail=f"Errore sottomissione server Civitas: {res.get('error')}")

# Ollama endpoints
@api_router.get("/ollama/status")
async def get_ollama_status(session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    ollama_url = s.ollama_url if s else "http://localhost:11434"
    return await OllamaService.check_status(ollama_url)

@api_router.get("/ollama/benchmark")
def get_ollama_benchmark():
    return OllamaService.get_hardware_benchmark()

@api_router.get("/ollama/models")
async def get_ollama_models(session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    ollama_url = s.ollama_url if s else "http://localhost:11434"
    return await OllamaService.list_models(ollama_url)

@api_router.get("/ollama/catalog")
async def get_ollama_catalog(session: Session = Depends(get_session)):
    """Returns curated catalog of popular Ollama models with installed status."""
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    ollama_url = s.ollama_url if s else "http://localhost:11434"
    status = await OllamaService.check_status(ollama_url)
    installed = status.get("models", [])
    return OllamaService.get_model_catalog(installed)

@api_router.post("/ollama/pull")
async def pull_ollama_model(data: OllamaPullSchema, session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    ollama_url = s.ollama_url if s else "http://localhost:11434"
    res = await OllamaService.pull_model(ollama_url, data.model_name)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@api_router.post("/ollama/chat")
async def chat_ollama_model(data: OllamaChatSchema, session: Session = Depends(get_session)):
    s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
    ollama_url = s.ollama_url if s else "http://localhost:11434"
    res = await OllamaService.generate_chat(ollama_url, data.model, data.prompt, data.system_prompt)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message"))
    return res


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

    # Sync generated tasks from civitas_backend server
    if target_url:
        try:
            gen_tasks = await CivitasServerClient.fetch_available_generated_tasks(target_url)
            for gt in gen_tasks:
                tid = str(gt.get("id"))
                existing = task_repo.get_by_id(tid)
                if not existing:
                    task_repo.save(LocalTask(
                        id=tid,
                        title=gt.get("title", f"Task {tid}"),
                        description=gt.get("description", ""),
                        task_type=gt.get("task_type", "DOWNLOAD_ARTICLES"),
                        status="PENDING",
                        progress=0,
                        result_data=gt.get("result_data"),
                        created_at=datetime.utcnow().isoformat(),
                        updated_at=datetime.utcnow().isoformat()
                    ))
        except Exception as gen_err:
            print(f"Warning: sync generated tasks skipped: {gen_err}")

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

@api_router.post("/reset-all")
async def reset_all_database(session: Session = Depends(get_session)):
    try:
        CANCELLED_LLM_TASKS.clear()
    except Exception:
        pass
    tasks = session.exec(select(LocalTask)).all()
    for t in tasks:
        t.status = "PENDING"
        t.progress = 0
        t.result_data = None
        t.logs = "⚠️ Task resettato. Fai clic su 'Esegui' per riavviare l'acquisizione.\n"
        session.add(t)
    session.commit()
    return {"status": "success", "message": f"Tutti i {len(tasks)} task sono stati resettati allo stato iniziale."}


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

@api_router.get("/proposals/remote")
async def list_remote_proposals(session: Session = Depends(get_session)):
    """Fetch proposals directly from civitas_backend with supporters, consensus and statuses."""
    settings_repo = SettingsRepository(session)
    s = settings_repo.get()
    target_url = s.target_civitas_url or "http://localhost:8030"
    remote_props = await CivitasServerClient.fetch_server_proposals(target_url)
    return {"items": remote_props, "count": len(remote_props)}

@api_router.get("/proposals/{proposal_id}/compare/{other_id}")
async def compare_proposals(proposal_id: str, other_id: str, session: Session = Depends(get_session)):
    """Confronta due proposte (remote o locali) evidenziando consensus, sovrapposizioni e differenze."""
    settings_repo = SettingsRepository(session)
    proposal_repo = ProposalRepository(session)
    s = settings_repo.get()
    target_url = s.target_civitas_url or "http://localhost:8030"

    p_a = proposal_repo.get_by_id(proposal_id)
    p_b = proposal_repo.get_by_id(other_id)

    # If both proposals have server_proposal_id, attempt server-side compare
    server_id_a = p_a.server_proposal_id if p_a and p_a.server_proposal_id else proposal_id
    server_id_b = p_b.server_proposal_id if p_b and p_b.server_proposal_id else other_id

    if server_id_a and server_id_b:
        remote_comp = await CivitasServerClient.compare_proposals(target_url, server_id_a, server_id_b)
        if remote_comp:
            return remote_comp

    if not p_a or not p_b:
        raise HTTPException(status_code=404, detail="Impossibile trovare entrambe le proposte per il confronto.")

    # Local comparison fallback
    import json
    def safe_parse(val):
        if not val:
            return {}
        if isinstance(val, (dict, list)):
            return val
        try:
            return json.loads(val)
        except Exception:
            return {}

    patch_a = safe_parse(p_a.patch_json)
    patch_b = safe_parse(p_b.patch_json)

    def extract_rels(p_obj):
        rels = []
        if isinstance(p_obj, dict):
            for k in ["relations", "normative_relations", "linked_laws"]:
                if isinstance(p_obj.get(k), list):
                    rels.extend(p_obj[k])
            if "articles" in p_obj and isinstance(p_obj["articles"], list):
                for art in p_obj["articles"]:
                    if isinstance(art, dict) and "relations" in art and isinstance(art["relations"], list):
                        rels.extend(art["relations"])
        elif isinstance(p_obj, list):
            for item in p_obj:
                if isinstance(item, dict):
                    if item.get("path") in ["/relations", "/normative_relations"]:
                        val = item.get("value")
                        if isinstance(val, list):
                            rels.extend(val)
        return rels

    rels_a = extract_rels(patch_a)
    rels_b = extract_rels(patch_b)

    def rel_sig(r):
        return (
            str(r.get("source_article") or r.get("source_id") or ""),
            str(r.get("target_article") or r.get("target_id") or r.get("title") or ""),
            str(r.get("family") or r.get("relation_type") or "")
        )

    map_a = {rel_sig(r): r for r in rels_a}
    map_b = {rel_sig(r): r for r in rels_b}

    common_keys = set(map_a.keys()) & set(map_b.keys())
    common_rels = [map_a[k] for k in common_keys]
    diff_a = [map_a[k] for k in map_a if k not in common_keys]
    diff_b = [map_b[k] for k in map_b if k not in common_keys]

    total_unique = max(1, len(set(map_a.keys()) | set(map_b.keys())))
    consensus_score = round(len(common_keys) / total_unique, 2) if (len(map_a) > 0 or len(map_b) > 0) else 1.0

    return {
        "proposal_a": {
            "id": p_a.id,
            "title": p_a.title,
            "status": p_a.status,
            "target_id": p_a.target_id,
            "supporters": 1
        },
        "proposal_b": {
            "id": p_b.id,
            "title": p_b.title,
            "status": p_b.status,
            "target_id": p_b.target_id,
            "supporters": 1
        },
        "relationship": "ALTERNATIVE" if consensus_score < 1.0 else "DUPLICATE",
        "consensus_score": consensus_score,
        "is_identical": consensus_score == 1.0,
        "common_operations_count": len(common_rels),
        "differences_count": len(diff_a) + len(diff_b),
        "common_relations": common_rels,
        "exclusive_to_a": diff_a,
        "exclusive_to_b": diff_b
    }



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

def _clean_art_id(val: any) -> str:
    if not val:
        return ""
    str_val = str(val).lower().strip()
    match = re.search(r"(\d+[\w\-]*)", str_val)
    return match.group(1).replace("[^a-z0-9]", "") if match else str_val.replace("[^a-z0-9]", "")

def _get_versions_for_article(task_data: dict, article_name: str) -> list:
    target_id = _clean_art_id(article_name)
    versions = []
    for v in task_data.get("article_versions", []):
        v1 = _clean_art_id(v.get("article_id"))
        v2 = _clean_art_id(v.get("source_article"))
        v3 = _clean_art_id(v.get("article"))
        if v1 == target_id or v2 == target_id or v3 == target_id:
            versions.append(v)
    return versions

def _process_llm_relations_background(task_id: str, target_article: str, text_to_analyze: str, selected_model: str, ollama_url: str, system_prompt: str):
    try:
        import asyncio
        from db.database import engine
        from db.models import LocalTask
        from sqlmodel import Session, select
        import uuid
        from datetime import datetime, timezone

        # 1. Load task data first
        with Session(engine) as session:
            task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            if not task or not task.result_data:
                return
            task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data

        versions = _get_versions_for_article(task_data, target_article)
        if not versions:
            versions = [{
                "id": f"{task_id}-art-{_clean_art_id(target_article)}-v1",
                "version_label": "Testo Principale",
                "text": text_to_analyze or f"Articolo {target_article}"
            }]

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        all_extracted_rels = []

        # Analyze each version
        for ver in versions:
            v_text = ver.get("text", "")
            if not v_text:
                continue

            v_label = ver.get("version_label", "Testo Principale")
            v_id = ver.get("id", "")

            now_str = datetime.now().strftime("%H:%M:%S")
            ver_log = f"[{now_str}] 🤖 AI Engine ({selected_model}): Analisi in corso per {target_article} - Versione {v_label}...\n"
            with Session(engine) as session:
                task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                if task:
                    task.logs = (task.logs or "") + ver_log
                    session.add(task)
                    session.commit()

            res = None
            try:
                res = loop.run_until_complete(asyncio.wait_for(
                    OllamaService.generate_chat(
                        ollama_url=ollama_url,
                        model=selected_model,
                        prompt=f"Testo Disposizione Normativa da analizzare:\n\"{v_text[:3500]}\"",
                        system_prompt=system_prompt
                    ),
                    timeout=180.0
                ))
            except Exception as ex:
                res = {"status": "error", "message": f"Timeout 180s per {target_article} ({v_label}): {ex}"}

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
                for rel in extracted_rels:
                    rel["source_version_id"] = v_id
                    rel["source_version_label"] = v_label
                    all_extracted_rels.append(rel)

        # Post-process all extracted relations across all versions
        with Session(engine) as session:
            task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            if not task or not task.result_data:
                return
            task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
            active_jobs = task_data.setdefault("active_llm_jobs", {})

            # 1. Registra l'articolo tra quelli analizzati con LLM
            analyzed_llm = set(task_data.get("analyzed_articles_llm", []))
            analyzed_llm.add(target_article)
            task_data["analyzed_articles_llm"] = list(analyzed_llm)

            # Rimuovi relazioni preesistenti per questo articolo
            task_data["normative_relations"] = [
                r for r in task_data.get("normative_relations", [])
                if r.get("source_article") != target_article
            ]

            # Tag relations and save
            for rel in all_extracted_rels:
                rel["source_article"] = target_article
                rel["identification_method"] = "OLLAMA_LLM_EXTRACTED"
                rel["identification_label"] = f"Estratto con Ollama ({selected_model})"
                rel["was_ai_generated"] = True
                rel["created_by_ai"] = True
                rel["llm_model"] = selected_model
                rel["full_system_prompt"] = system_prompt
                rel["history"] = [
                    {
                        "event_id": f"evt-{uuid.uuid4().hex[:8]}",
                        "action": "CREATED_BY_AI",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "actor": {
                            "type": "AI",
                            "name": f"Ollama AI Engine ({selected_model})",
                            "model": selected_model,
                            "prompt_version": "normative-relation-extraction-v1.yaml",
                            "system_prompt": system_prompt
                        },
                        "snapshot": {
                            "family": rel.get("family", "REFERENCE"),
                            "target_text": rel.get("target", {}).get("raw_text") or rel.get("target_article", "") if isinstance(rel.get("target"), dict) else rel.get("target_article", ""),
                            "evidence": rel.get("source_evidence", "")
                        }
                    }
                ]
                
                # Check for abrogation context
                if rel.get("family") == "AMENDMENT" or "REPEAL" in str(rel.get("type", "")).upper():
                    rel["is_abrogated_transfer"] = True
                    rel["transfer_note"] = "Abrogazione trasferita e registrata nella scheda Leggi Abroganti."
                
                task_data.setdefault("normative_relations", []).append(rel)

            # Deduplica
            unique_norm_rels = []
            seen_rels = set()
            for r in task_data.get("normative_relations", []):
                t_art = r.get("target_article") or r.get("target", {}).get("raw_text") or ""
                key = (r.get("source_article"), r.get("source_version_id"), r.get("family"), t_art, r.get("source_evidence", "")[:40])
                if key not in seen_rels:
                    seen_rels.add(key)
                    unique_norm_rels.append(r)
            task_data["normative_relations"] = unique_norm_rels
            task_data["normative_references"] = unique_norm_rels

            # Complete single job status
            if target_article in active_jobs:
                del active_jobs[target_article]

            task.result_data = json.dumps(task_data, ensure_ascii=False)
            task.logs = (task.logs or "") + f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Estrazione AI completata per {target_article} (analizzate {len(versions)} versioni storiche).\n"
            task.updated_at = datetime.now(timezone.utc).isoformat()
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
        import uuid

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

            versions = _get_versions_for_article(t_data, art_name)
            if not versions:
                art_text = articles_map.get(str(art_name).strip().lower(), "")
                if not art_text:
                    for a in t_data.get("articles", []):
                        a_art = str(a.get("article", "")).lower()
                        a_num = str(a.get("numero", "")).lower()
                        t_target = str(art_name).lower()
                        if t_target in a_art or a_art in t_target or (a_num and a_num in t_target):
                            art_text = a.get("text") or a.get("content") or ""
                            break
                if not art_text:
                    art_text = f"Disposizione normativa {art_name}"
                versions = [{
                    "id": f"{task_id}-art-{_clean_art_id(art_name)}-v1",
                    "version_label": "Testo Principale",
                    "text": art_text
                }]

            all_extracted_rels = []

            for ver in versions:
                v_text = ver.get("text", "")
                if not v_text:
                    continue
                v_label = ver.get("version_label", "Testo Principale")
                v_id = ver.get("id", "")

                now_str = datetime.now().strftime('%H:%M:%S')
                art_log = f"[{now_str}] 🤖 AI Engine ({selected_model}): Analisi per {art_name} - Versione {v_label} ({idx}/{total_count})...\n"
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
                            "current_article": f"{art_name} ({v_label})",
                            "started_at": a_jobs.get("bulk", {}).get("started_at", time.time()),
                            "last_updated_at": time.time()
                        }
                        task.logs = (task.logs or "") + art_log
                        task.result_data = json.dumps(t_data, ensure_ascii=False)
                        task.updated_at = datetime.now(timezone.utc).isoformat()
                        session.add(task)
                        session.commit()

                full_txt = f"{art_name} ({v_label}): {v_text}"
                res = OllamaService.generate_chat_sync(
                    ollama_url=ollama_url,
                    model=selected_model,
                    prompt=f"Testo Disposizione Normativa da analizzare:\n\"{full_txt[:3500]}\"",
                    system_prompt=system_prompt,
                    timeout=180.0
                )
                if not res or res.get("status") != "success":
                    now_str = datetime.now().strftime('%H:%M:%S')
                    err_msg = res.get("message") if res else "Nessuna risposta"
                    timeout_log = f"[{now_str}] ⚠️ {err_msg} per {art_name} ({v_label}). Passaggio al successivo...\n"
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
                                "stale_article": f"{art_name} ({v_label})",
                                "last_updated_at": time.time()
                            }
                            task.logs = (task.logs or "") + timeout_log
                            task.result_data = json.dumps(t_data, ensure_ascii=False)
                            task.updated_at = datetime.now(timezone.utc).isoformat()
                            session.add(task)
                            session.commit()
                    continue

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
                for rel in extracted_rels:
                    rel["source_version_id"] = v_id
                    rel["source_version_label"] = v_label
                    all_extracted_rels.append(rel)

            with Session(engine) as session:
                task = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
                if not task or not task.result_data:
                    continue
                task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data

                existing_rels = task_data.get("normative_relations", [])
                llm_articles = set(task_data.get("llm_analyzed_articles", []))
                llm_articles.add(art_name)
                task_data["llm_analyzed_articles"] = list(llm_articles)

                updated_rels = [r for r in existing_rels if r.get("source_article") != art_name]
                if all_extracted_rels:
                    for rel in all_extracted_rels:
                        rel["source_article"] = art_name
                        rel["identification_method"] = "OLLAMA_LLM_AUTO"
                        rel["identification_label"] = f"Estratto con AI Engine ({selected_model})"
                        rel["was_ai_generated"] = True
                        rel["created_by_ai"] = True
                        rel["llm_model"] = selected_model
                        rel["full_system_prompt"] = system_prompt
                        rel["history"] = [
                            {
                                "event_id": f"evt-{uuid.uuid4().hex[:8]}",
                                "action": "CREATED_BY_AI",
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                                "actor": {
                                    "type": "AI",
                                    "name": f"Ollama AI Engine ({selected_model})",
                                    "model": selected_model,
                                    "prompt_version": "normative-relation-extraction-v1.yaml",
                                    "system_prompt": system_prompt
                                },
                                "snapshot": {
                                    "family": rel.get("family", "REFERENCE"),
                                    "target_text": rel.get("target", {}).get("raw_text") or rel.get("target_article", "") if isinstance(rel.get("target"), dict) else rel.get("target_article", ""),
                                    "evidence": rel.get("source_evidence", "")
                                }
                            }
                        ]
                        
                        # Editorial check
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

                # Deduplicate
                unique_norm_rels = []
                seen_rels = set()
                for r in updated_rels:
                    t_art = r.get("target_article") or r.get("target", {}).get("raw_text") or ""
                    key = (r.get("source_article"), r.get("source_version_id"), r.get("family"), t_art, r.get("source_evidence", "")[:40])
                    if key not in seen_rels:
                        seen_rels.add(key)
                        unique_norm_rels.append(r)

                task_data["normative_relations"] = unique_norm_rels
                task_data["normative_references"] = unique_norm_rels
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
    target_raw_clean = (target_raw or "").strip().lower()
    source_article_clean = (source_article or "").strip().lower()
    source_evidence = (data.get("source_evidence") or "").strip().lower()

    for r in rels:
        r_src = (r.get("source_article") or "").strip().lower()
        r_raw = (r.get("target", {}).get("raw_text") or "").strip().lower()
        r_art = (r.get("target", {}).get("provision", {}).get("article") or "").strip().lower()
        r_tgt_alt = (r.get("target_article") or "").strip().lower()
        r_ev = (r.get("source_evidence") or "").strip().lower()

        # Match source article (e.g. "art. 23" vs "art. 23")
        is_src_match = (r_src == source_article_clean or r_src.replace(" ", "") == source_article_clean.replace(" ", ""))

        # Match target
        is_tgt_match = (
            target_raw_clean in (r_raw, r_art, r_tgt_alt) or
            (r_raw and r_raw in target_raw_clean) or
            (r_art and r_art in target_raw_clean) or
            (source_evidence and len(source_evidence) > 5 and source_evidence[:25] in r_ev) or
            data.get("delete_all_for_source")
        )

        if is_src_match and is_tgt_match:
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
    
    now_iso = datetime.now(timezone.utc).isoformat()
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
        "identification_label": "✍️ Aggiunto Manualmente dall'Utente",
        "confidence_score": 100,
        "created_by": "User",
        "created_at": now_iso,
        "modified_by_human": False,
        "was_ai_generated": False,
        "history": [
            {
                "event_id": f"evt-{uuid.uuid4().hex[:8]}",
                "action": "CREATED_BY_USER",
                "timestamp": now_iso,
                "actor": {"type": "HUMAN", "name": "Utente Civitas", "user_id": "usr-local"},
                "snapshot": {
                    "family": family,
                    "target_text": target_text,
                    "evidence": evidence or target_text
                }
            }
        ],
        "provenance": {
            "source": "MANUAL_USER_INPUT",
            "method": "MANUAL",
            "user": "Utente Civitas",
            "timestamp": now_iso
        }
    }
    rels.append(new_rel)
    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)
    return {"status": "success", "relation": new_rel}


@api_router.post("/update-normative-relation")
def update_normative_relation(data: Dict[str, Any], session: Session = Depends(get_session)):
    task_id = data.get("task_id")
    source_article = data.get("source_article")
    original_target_raw = data.get("original_target_raw")
    original_source_evidence = data.get("original_source_evidence")
    target_text = data.get("target_text")
    family = data.get("family", "REFERENCE")
    evidence = data.get("evidence", "")
    note = data.get("note", "")

    task_repo = TaskRepository(session)
    task = task_repo.get_by_id(task_id)
    if not task or not task.result_data:
        raise HTTPException(status_code=404, detail="Task non trovato.")

    task_data = json.loads(task.result_data) if isinstance(task.result_data, str) else task.result_data
    rels = task_data.setdefault("normative_relations", [])

    now_iso = datetime.now(timezone.utc).isoformat()
    orig_target_clean = (original_target_raw or "").strip().lower()
    source_article_clean = (source_article or "").strip().lower()
    orig_ev_clean = (original_source_evidence or "").strip().lower()

    target_rel = None
    for r in rels:
        r_src = (r.get("source_article") or "").strip().lower()
        r_raw = (r.get("target", {}).get("raw_text") or "").strip().lower()
        r_art = (r.get("target", {}).get("provision", {}).get("article") or "").strip().lower()
        r_tgt_alt = (r.get("target_article") or "").strip().lower()
        r_ev = (r.get("source_evidence") or "").strip().lower()

        is_src_match = (r_src == source_article_clean or r_src.replace(" ", "") == source_article_clean.replace(" ", ""))
        is_tgt_match = (
            (orig_target_clean and (orig_target_clean in (r_raw, r_art, r_tgt_alt) or r_raw in orig_target_clean or r_art in orig_target_clean)) or
            (orig_ev_clean and len(orig_ev_clean) > 5 and orig_ev_clean[:25] in r_ev)
        )
        if is_src_match and is_tgt_match:
            target_rel = r
            break

    if not target_rel:
        target_rel = {
            "source_article": source_article,
            "family": family,
            "type": "MANUAL",
            "object_kind": "REFERENCE",
            "source_evidence": evidence or target_text,
            "target": {
                "raw_text": target_text,
                "provision": {"article": target_text if "art" in target_text.lower() else None}
            },
            "history": [
                {
                    "event_id": f"evt-{uuid.uuid4().hex[:8]}",
                    "action": "CREATED_BY_REGEX",
                    "timestamp": now_iso,
                    "actor": {"type": "REGEX", "name": "Algoritmo Scansione Euristiche"},
                    "snapshot": {
                        "family": "REFERENCE",
                        "target_text": original_target_raw or target_text,
                        "evidence": original_source_evidence or evidence
                    }
                }
            ]
        }
        rels.append(target_rel)

    meth = str(target_rel.get("identification_method", "")).upper()
    lbl = str(target_rel.get("identification_label", "")).lower()
    is_ai = ("OLLAMA" in meth or "LLM" in meth or "ollama" in lbl or "ai" in lbl or target_rel.get("created_by_ai") or target_rel.get("was_ai_generated"))

    history = target_rel.setdefault("history", [])
    if not history:
        init_action = "CREATED_BY_AI" if is_ai else "CREATED_BY_USER"
        init_actor = {"type": "AI", "name": "Ollama AI Engine", "model": target_rel.get("llm_model", "llama3.1")} if is_ai else {"type": "HUMAN", "name": target_rel.get("created_by", "Utente Civitas")}
        history.append({
            "event_id": f"evt-{uuid.uuid4().hex[:8]}",
            "action": init_action,
            "timestamp": target_rel.get("created_at") or now_iso,
            "actor": init_actor,
            "snapshot": {
                "family": target_rel.get("family", "REFERENCE"),
                "target_text": target_rel.get("target", {}).get("raw_text") or target_rel.get("target_article", ""),
                "evidence": target_rel.get("source_evidence", "")
            }
        })

    old_fam = target_rel.get("family", "REFERENCE")
    old_target = target_rel.get("target", {}).get("raw_text") or target_rel.get("target_article", "")
    old_ev = target_rel.get("source_evidence", "")

    diff = {}
    if old_fam != family:
        diff["family"] = {"old": old_fam, "new": family}
    if old_target != target_text:
        diff["target_text"] = {"old": old_target, "new": target_text}
    if old_ev != evidence:
        diff["evidence"] = {"old": old_ev, "new": evidence}

    history.append({
        "event_id": f"evt-{uuid.uuid4().hex[:8]}",
        "action": "MODIFIED_BY_HUMAN",
        "timestamp": now_iso,
        "actor": {
            "type": "HUMAN",
            "name": "Utente Civitas",
            "user_id": "usr-local"
        },
        "diff": diff,
        "note": note or "Modificato tramite Civitas Client"
    })

    target_rel["family"] = family
    target_rel["source_evidence"] = evidence or target_text
    target_rel["target"] = {
        "raw_text": target_text,
        "provision": {"article": target_text if "art" in target_text.lower() else None}
    }
    target_rel["was_ai_generated"] = is_ai
    target_rel["created_by_ai"] = is_ai
    target_rel["modified_by_human"] = True
    target_rel["current_status"] = "HUMAN_EDITED"
    target_rel["updated_at"] = now_iso
    target_rel["updated_by"] = "Utente Civitas"

    if is_ai:
        target_rel["identification_method"] = "AI_GENERATED_HUMAN_MODIFIED"
        target_rel["identification_label"] = "🤖 Scritto da AI – ✍️ Modificato dall'Uomo"
    else:
        target_rel["identification_method"] = "USER_MANUAL_MODIFIED"
        target_rel["identification_label"] = "✍️ Modificato dall'Uomo"

    task.result_data = json.dumps(task_data, ensure_ascii=False)
    task_repo.save(task)
    return {"status": "success", "relation": target_rel}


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

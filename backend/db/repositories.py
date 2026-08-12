"""
Civitas Client - Repository Wrappers
Incapsulamento di tutte le query di accesso al database SQLite per rimuovere chiamate dirette SQLModel dalle API.
"""

from typing import List, Optional
from sqlmodel import Session, select
from db.models import LocalSettings, LocalTask, LocalProposal, CachedPrompt
from config import settings


class SettingsRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self) -> LocalSettings:
        s = self.session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
        if not s:
            s = LocalSettings(
                id=1,
                civitas_mode=settings.CIVITAS_MODE,
                civitas_dev_url=settings.CIVITAS_DEV_SERVER,
                civitas_remote_url=settings.CIVITAS_REMOTE_SERVER,
                ollama_url=settings.OLLAMA_URL
            )
            self.session.add(s)
            self.session.commit()
            self.session.refresh(s)
        return s

    def update_user_token(self, token: Optional[str]) -> LocalSettings:
        s = self.get()
        s.user_token = token
        self.session.add(s)
        self.session.commit()
        self.session.refresh(s)
        return s


class TaskRepository:
    def __init__(self, session: Session):
        self.session = session

    def check_and_mark_stale_tasks(self, timeout_seconds: int = 120) -> int:
        from datetime import datetime, timezone
        stale_count = 0
        now = datetime.now(timezone.utc)
        in_progress_tasks = list(self.session.exec(select(LocalTask).where(LocalTask.status == "IN_PROGRESS")).all())
        
        for t in in_progress_tasks:
            is_stale = False
            if not t.updated_at:
                is_stale = True
            else:
                try:
                    dt = datetime.fromisoformat(t.updated_at)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    elapsed = (now - dt).total_seconds()
                    # Only mark as stale if elapsed time genuinely exceeds timeout_seconds (120s)
                    # Ignore negative elapsed time (caused by local vs UTC clock differences)
                    if elapsed > timeout_seconds:
                        is_stale = True
                except Exception:
                    is_stale = True
            
            if is_stale:
                t.status = "STALE"
                now_str = datetime.now().strftime("%H:%M:%S")
                stale_msg = f"\n[{now_str}] ⚠️ Task inattivo/bloccato (STALE). Puoi cliccare su 'Riprendi' per proseguire l'acquisizione dal punto di blocco o 'Ricomincia' per ripartire da 0.\n"
                t.logs = (t.logs or "") + stale_msg
                self.session.add(t)
                stale_count += 1
        
        if stale_count > 0:
            self.session.commit()
        return stale_count

    def get_all(self) -> List[LocalTask]:
        self.check_and_mark_stale_tasks()
        return list(self.session.exec(select(LocalTask)).all())

    def get_by_id(self, task_id: str) -> Optional[LocalTask]:
        self.check_and_mark_stale_tasks()
        return self.session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()

    def save(self, task: LocalTask) -> LocalTask:
        self.session.add(task)
        self.session.commit()
        self.session.refresh(task)
        return task


class ProposalRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_all(self) -> List[LocalProposal]:
        return list(self.session.exec(select(LocalProposal)).all())

    def get_by_id(self, proposal_id: str) -> Optional[LocalProposal]:
        # Cerca per ID proposal esatto (es. prop-task-id o server_proposal_id)
        p = self.session.exec(select(LocalProposal).where(LocalProposal.id == proposal_id)).first()
        if not p:
            p = self.session.exec(select(LocalProposal).where(LocalProposal.server_proposal_id == proposal_id)).first()
        return p

    def get_by_task_id(self, task_id: str) -> Optional[LocalProposal]:
        prop_id = f"prop-{task_id}" if not task_id.startswith("prop-") else task_id
        return self.session.exec(select(LocalProposal).where(LocalProposal.id == prop_id)).first()

    def get_by_target_id(self, target_id: str) -> Optional[LocalProposal]:
        return self.session.exec(select(LocalProposal).where(LocalProposal.target_id == target_id)).first()

    def save(self, proposal: LocalProposal) -> LocalProposal:
        self.session.add(proposal)
        self.session.commit()
        self.session.refresh(proposal)
        return proposal

    def delete(self, proposal: LocalProposal) -> None:
        self.session.delete(proposal)
        self.session.commit()


class PromptRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_all(self) -> List[CachedPrompt]:
        return list(self.session.exec(select(CachedPrompt)).all())

    def get_by_id(self, prompt_id: str) -> Optional[CachedPrompt]:
        return self.session.exec(select(CachedPrompt).where(CachedPrompt.id == prompt_id)).first()

    def save(self, prompt: CachedPrompt) -> CachedPrompt:
        self.session.add(prompt)
        self.session.commit()
        self.session.refresh(prompt)
        return prompt

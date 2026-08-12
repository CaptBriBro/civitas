from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class LocalSettings(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: int = Field(default=1, primary_key=True)
    civitas_mode: str = Field(default="dev")  # "dev" or "remote"
    civitas_dev_url: str = Field(default="http://localhost:8030/api/v1")
    civitas_remote_url: str = Field(default="https://api.civitas.org/api/v1")
    ollama_url: str = Field(default="http://localhost:11434")
    user_token: Optional[str] = Field(default=None)
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class LocalTask(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: str = Field(primary_key=True)
    title: str
    description: str
    task_type: str  # e.g., "DOWNLOAD_ARTICLES", "CHECK_UPDATES", "GENERATE_MENTIONS"
    status: str = Field(default="PENDING")  # PENDING, IN_PROGRESS, COMPLETED, FAILED
    progress: int = Field(default=0)  # 0 to 100
    logs: Optional[str] = Field(default="")
    result_data: Optional[str] = Field(default=None)  # JSON payload of articles, mentions or updates
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class LocalProposal(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: str = Field(primary_key=True)
    title: str
    target_type: str  # LEGAL_RULE, FACT_PATTERN, PROVISION, CONSTITUTIONAL_SOURCE
    target_id: Optional[str] = None
    reason: str
    patch_json: str  # JSON payload
    status: str = Field(default="DRAFT")  # DRAFT, SUBMITTED, APPROVED, REJECTED
    server_proposal_id: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class CachedPrompt(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: str = Field(primary_key=True)
    name: str
    description: str
    template: str
    version: str = Field(default="1.0.0")

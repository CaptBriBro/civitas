from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field

class LocalSettings(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: str = Field(default="default", primary_key=True)
    server_auth_token: Optional[str] = None
    target_civitas_url: str = Field(default="http://localhost:8030")
    ollama_url: str = Field(default="http://localhost:11434")
    default_ollama_model: Optional[str] = Field(default="llama3.1:latest")
    user_identity: Optional[str] = None
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class LocalTask(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: str = Field(primary_key=True)
    title: str
    description: str
    task_type: str
    status: str = Field(default="PENDING")
    progress: int = Field(default=0)
    logs: Optional[str] = None
    result_data: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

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
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class CachedPrompt(SQLModel, table=True):
    __table_args__ = {"extend_existing": True}
    id: str = Field(primary_key=True)
    name: str
    description: str
    template: str
    version: str = Field(default="1.0.0")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

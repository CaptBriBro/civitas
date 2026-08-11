import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine, select

from main import app
from db.database import get_session
from db.models import LocalTask, LocalSettings, LocalProposal

from sqlalchemy.pool import StaticPool

# Use isolated in-memory SQLite database for test suite so real civitas_client.db is NEVER touched!
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)


def override_get_session():
    with Session(test_engine) as session:
        yield session

app.dependency_overrides[get_session] = override_get_session
client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_test_db():
    SQLModel.metadata.create_all(test_engine)
    with Session(test_engine) as session:
        s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
        if not s:
            s = LocalSettings(id=1, user_token=None)
            session.add(s)
            session.commit()
    yield
    SQLModel.metadata.drop_all(test_engine)

def test_server_status_has_token_flag():
    """Verifica che GET /api/server/status restituisca has_token True se user_token è presente, False altrimenti."""
    # 1. Quando user_token è None
    res1 = client.get("/api/server/status")
    assert res1.status_code == 200
    assert res1.json()["has_token"] is False

    # 2. Imposta token e ricalcola
    with Session(test_engine) as session:
        s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
        s.user_token = "li_live_sample_token_123"
        session.add(s)
        session.commit()

    res2 = client.get("/api/server/status")
    assert res2.status_code == 200
    assert res2.json()["has_token"] is True

@patch("services.civitas_server_client.CivitasServerClient.submit_proposal")
def test_task_submission_saves_token_to_local_settings(mock_submit):
    """Verifica che la sottomissione con token salvato aggiorni LocalSettings ed il token utente."""
    mock_submit.return_value = {"success": True, "data": {"id": "PROP-TEST-999"}}

    task_id = "test-task-sub-1"
    with Session(test_engine) as session:
        t = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
        if not t:
            t = LocalTask(
                id=task_id,
                title="Task Test Sottomissione",
                description="Descrizione task di test per sottomissione",
                task_type="DOWNLOAD_ARTICLES",
                status="COMPLETED",
                result_data='{"articles_count": 5}'
            )
            session.add(t)
        else:
            t.status = "COMPLETED"
            session.add(t)
        session.commit()

    test_token = "li_live_auto_saved_key_789"
    res = client.post(f"/api/tasks/{task_id}/submit?token={test_token}")
    assert res.status_code == 200
    assert res.json()["success"] is True

    # Verifica che il token sia stato salvato automaticamente in LocalSettings
    with Session(test_engine) as session:
        s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
        assert s.user_token == test_token

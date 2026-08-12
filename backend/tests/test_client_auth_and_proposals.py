import json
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
            s = LocalSettings(id=1, server_auth_token=None)
            session.add(s)
            session.commit()
    yield
    SQLModel.metadata.drop_all(test_engine)

@patch("services.civitas_server_client.CivitasServerClient.fetch_user_profile")
def test_server_status_has_token_flag(mock_profile):
    """Verifica che GET /api/server/status restituisca has_token True se user_token è presente, False altrimenti."""
    mock_profile.return_value = {"id": "usr-1", "email": "test@civitas.org", "full_name": "Test User"}

    # 1. Quando user_token è None
    res1 = client.get("/api/server/status")
    assert res1.status_code == 200
    assert res1.json()["has_token"] is False

    # 2. Imposta token e ricalcola
    with Session(test_engine) as session:
        s = session.exec(select(LocalSettings).where(LocalSettings.id == 1)).first()
        s.server_auth_token = "li_live_sample_token_123"
        session.add(s)
        session.commit()

    res2 = client.get("/api/server/status")
    assert res2.status_code == 200
    assert res2.json()["has_token"] is True

@patch("services.civitas_server_client.CivitasServerClient.check_proposal_remote_status")
@patch("services.civitas_server_client.CivitasServerClient.submit_proposal")
def test_submitting_sub_task_does_not_mark_other_sub_tasks_as_submitted(mock_submit, mock_check_remote):
    """
    Verifica che sottomettendo una partizione (es. Preleggi) dello stesso Atto (ACT-CODICE-CIVILE),
    le altre partizioni dello stesso Atto (es. Libro I) NON vengano contrassegnate come sottomesse.
    """
    mock_submit.return_value = {"success": True, "data": {"id": "PROP-CC-PRELEGGI-123"}}
    mock_check_remote.return_value = {"exists": True, "data": {"status": "PENDING_REVIEW"}}

    with Session(test_engine) as session:
        t1 = LocalTask(
            id="task-cc-preleggi",
            title="Disposizioni sulla legge in generale (Preleggi)",
            description="Preleggi",
            task_type="DOWNLOAD_ARTICLES",
            status="COMPLETED",
            progress=100,
            result_payload=json.dumps({"parent_act_pub_id": "ACT-CODICE-CIVILE", "articles": []})
        )
        t2 = LocalTask(
            id="task-cc-lib1",
            title="Codice Civile – Libro I",
            description="Libro I",
            task_type="DOWNLOAD_ARTICLES",
            status="PENDING",
            progress=0,
            result_payload=json.dumps({"parent_act_pub_id": "ACT-CODICE-CIVILE", "articles": []})
        )
        session.add(t1)
        session.add(t2)
        session.commit()

    # Sottometti solo task-cc-preleggi
    res = client.post("/api/tasks/task-cc-preleggi/submit?token=dev-token-test")
    assert res.status_code == 200

    # Verifica la lista dei task
    tasks_res = client.get("/api/tasks")
    assert tasks_res.status_code == 200
    tasks_by_id = {t["id"]: t for t in tasks_res.json()}

    assert tasks_by_id["task-cc-preleggi"]["status"] == "SUBMITTED"
    assert tasks_by_id["task-cc-lib1"]["status"] == "PENDING"


@patch("services.civitas_server_client.CivitasServerClient.submit_proposal")
def test_submitting_sub_task_does_not_overwrite_proposal_title(mock_submit):
    """
    Verifica che la sottomissione di partizioni distinte dello stesso Atto
    generi due proposte locali separate senza sovrascrivere il titolo della proposta precedente.
    """
    mock_submit.side_effect = lambda url, tok, payload: {"success": True, "data": {"id": f"SERVER-{payload['title']}"}}

    with Session(test_engine) as session:
        t1 = LocalTask(
            id="task-cc-preleggi",
            title="Disposizioni sulla legge in generale (Preleggi)",
            description="Preleggi",
            task_type="DOWNLOAD_ARTICLES",
            status="COMPLETED",
            progress=100,
            result_payload=json.dumps({"parent_act_pub_id": "ACT-CODICE-CIVILE", "articles": []})
        )
        t2 = LocalTask(
            id="task-cc-lib1",
            title="Codice Civile – Libro I",
            description="Libro I",
            task_type="DOWNLOAD_ARTICLES",
            status="COMPLETED",
            progress=100,
            result_payload=json.dumps({"parent_act_pub_id": "ACT-CODICE-CIVILE", "articles": []})
        )
        session.add(t1)
        session.add(t2)
        session.commit()

    res1 = client.post("/api/tasks/task-cc-preleggi/submit?token=dev-token-test")
    assert res1.status_code == 200

    res2 = client.post("/api/tasks/task-cc-lib1/submit?token=dev-token-test")
    assert res2.status_code == 200

    with Session(test_engine) as session:
        p1 = session.exec(select(LocalProposal).where(LocalProposal.id == "prop-task-cc-preleggi")).first()
        p2 = session.exec(select(LocalProposal).where(LocalProposal.id == "prop-task-cc-lib1")).first()

        assert p1 is not None
        assert p2 is not None
        assert "Preleggi" in p1.title
        assert "Libro I" in p2.title
        assert p1.id != p2.id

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
        assert s.server_auth_token == test_token


def test_stale_task_detection_and_resume():
    """Verifica che un task inattivo in IN_PROGRESS venga rilevato come STALE e che /resume riattivi il task."""
    stale_id = "test-stale-task-1"
    old_time = "2026-01-01T10:00:00"

    with Session(test_engine) as session:
        t = LocalTask(
            id=stale_id,
            title="Task Bloccato di Test",
            description="Task in esecuzione bloccato",
            task_type="DOWNLOAD_ARTICLES",
            status="IN_PROGRESS",
            progress=22,
            updated_at=old_time,
            result_data='{"articles_count": 7, "articles": [{"article": "Art. 1"}]}'
        )
        session.add(t)
        session.commit()

    # GET /api/tasks deve rilevare lo stato STALE
    res = client.get("/api/tasks")
    assert res.status_code == 200
    stale_task = next((item for item in res.json() if item["id"] == stale_id), None)
    assert stale_task is not None
    assert stale_task["status"] == "STALE"
    assert "STALE" in stale_task["logs"]

    # POST /api/tasks/{task_id}/resume deve riavviare il task senza azzerare il result_data
    with patch("services.task_runner.TaskRunnerService.execute_task_with_progress") as mock_exec:
        resume_res = client.post(f"/api/tasks/{stale_id}/resume")
        mock_exec.assert_called_once_with(stale_id, resume=True)


def test_task_run_resets_and_begins_execution():
    """Verifica che l'endpoint POST /api/tasks/{task_id}/run?resume=false azzera il checkpoint e imposta lo stato IN_PROGRESS."""
    task_id = "test-reset-run-task"
    with Session(test_engine) as session:
        t = LocalTask(
            id=task_id,
            title="Task da Azzerare",
            description="Task di prova per reset",
            task_type="DOWNLOAD_ARTICLES",
            status="COMPLETED",
            progress=100,
            result_data='{"articles_count": 31, "articles": [{"article": "Art. 1"}]}'
        )
        session.add(t)
        session.commit()

    with patch("services.task_runner.TaskRunnerService.execute_task_with_progress") as mock_exec:
        res = client.post(f"/api/tasks/{task_id}/run?resume=false")
        assert res.status_code == 200
        assert res.json()["status"] == "started"

        # Verifica che in DB il task sia immediatamente IN_PROGRESS con progress 0 e result_data None
        with Session(test_engine) as session:
            updated_t = session.exec(select(LocalTask).where(LocalTask.id == task_id)).first()
            assert updated_t.status == "IN_PROGRESS"
            assert updated_t.progress == 0
            assert updated_t.result_data is None
            assert "🚀 Avvio nuova esecuzione" in updated_t.logs



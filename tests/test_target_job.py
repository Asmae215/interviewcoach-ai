"""Étape 12 : entretien pour un autre poste et historique complet."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.models import CV, Interview
from tests.helpers import register
from tests.test_auth import play_interviews
from tests.test_evaluator import FakeLLM, evaluation, use_fake


def start(client: TestClient, candidate_id: int, **extra):
    return client.post(
        f"/candidates/{candidate_id}/interviews",
        json={"interview_type": "rh", "difficulty": "debutant", **extra},
    )


def prepare(client: TestClient, monkeypatch: pytest.MonkeyPatch, *evaluations: str) -> tuple[int, FakeLLM]:
    """Compte « Data Scientist » avec un CV déposé et analysé."""
    fake = use_fake(monkeypatch, *evaluations)
    candidate_id = register(client, target_job="Data Scientist")
    play_interviews(client, candidate_id, 0)  # dépose et analyse le CV
    return candidate_id, fake


def test_default_job_is_profile_job(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    candidate_id, _ = prepare(client, monkeypatch)
    interview = start(client, candidate_id).json()
    assert interview["target_job"] == "Data Scientist"


@pytest.mark.parametrize("empty", ["", "   "])
def test_empty_job_falls_back_to_profile(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, empty: str
) -> None:
    candidate_id, _ = prepare(client, monkeypatch)
    assert start(client, candidate_id, target_job=empty).json()["target_job"] == "Data Scientist"


def test_interview_for_another_job(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    candidate_id, fake = prepare(client, monkeypatch)
    interview = start(client, candidate_id, target_job="Comptable").json()

    assert interview["target_job"] == "Comptable"
    assert db.get(Interview, interview["id"]).target_job == "Comptable"
    # Le recruteur reçoit bien le nouveau poste, pas celui du profil
    assert fake.questions == 1
    state = json.loads(db.get(Interview, interview["id"]).state)
    assert state["target_job"] == "Comptable"
    # Le profil, lui, ne change pas
    assert client.get(f"/candidates/{candidate_id}").json()["target_job"] == "Data Scientist"


def test_weaknesses_kept_for_same_job_and_dropped_for_another(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    candidate_id, _ = prepare(client, monkeypatch)
    cv = db.query(CV).one()
    stored = json.loads(cv.analysis)
    stored["weaknesses"] = ["Pas de MLOps"]
    cv.analysis = json.dumps(stored)
    db.commit()
    assert stored["target_job"] == "Data Scientist"  # le poste de l'analyse est enregistré

    same = start(client, candidate_id).json()
    other = start(client, candidate_id, target_job="Comptable").json()
    db.expire_all()
    assert json.loads(db.get(Interview, same["id"]).state)["cv_analysis"]["weaknesses"] == ["Pas de MLOps"]
    # Les points faibles concernaient le poste de data scientist : ils ne valent pas pour comptable
    assert json.loads(db.get(Interview, other["id"]).state)["cv_analysis"]["weaknesses"] == []


def test_history_shows_job_of_each_interview(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    candidate_id, _ = prepare(client, monkeypatch, *[json.dumps(evaluation()) for _ in range(2)])
    start(client, candidate_id)
    start(client, candidate_id, target_job="Comptable")
    rows = client.get(f"/candidates/{candidate_id}/interviews").json()
    assert [row["target_job"] for row in rows] == ["Data Scientist", "Comptable"]


def test_old_interviews_without_job_column(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    """Un entretien créé avant l'étape 12 (colonne vide) affiche le poste gardé dans son état."""
    candidate_id, _ = prepare(client, monkeypatch)
    interview_id = start(client, candidate_id, target_job="Data Analyst").json()["id"]
    db.get(Interview, interview_id).target_job = None
    db.commit()
    rows = client.get(f"/candidates/{candidate_id}/interviews").json()
    assert rows[0]["target_job"] == "Data Analyst"


def test_job_too_long_is_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    candidate_id, _ = prepare(client, monkeypatch)
    assert start(client, candidate_id, target_job="x" * 151).status_code == 422

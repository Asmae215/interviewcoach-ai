"""Tests de la gamification (F6, étape 15) : XP, niveaux, badges."""

import json

import pytest
from fastapi.testclient import TestClient

from backend.services import gamification
from tests.helpers import register
from tests.test_evaluator import evaluation
from tests.test_game import FakeLLM, ready, use, verdict


class Fake(FakeLLM):
    """Ajoute l'évaluateur (avis de fin d'entretien) au faux LLM du jeu."""

    def __init__(self, *verdicts, averages=(3,)):
        super().__init__(*verdicts)
        self.averages = list(averages)

    def __call__(self, prompt, system="", **kwargs):
        if "GRILLE FIXE" in system or "FIXED GRID" in system:
            return json.dumps(evaluation(score=self.averages.pop(0)))
        return super().__call__(prompt, system, **kwargs)


def progress(client: TestClient, candidate_id: int) -> dict:
    response = client.get(f"/candidates/{candidate_id}/progress")
    assert response.status_code == 200, response.text
    return response.json()


def earned(data: dict) -> set[str]:
    return {b["id"] for b in data["badges"] if b["earned"]}


def finish_interview(client: TestClient, candidate_id: int, **extra) -> None:
    interview = client.post(
        f"/candidates/{candidate_id}/interviews",
        json={"interview_type": "rh", "difficulty": "debutant", **extra},
    ).json()
    for _ in range(6):
        client.post(f"/interviews/{interview['id']}/answers", json={"answer": "Ma réponse."})
    assert client.post(f"/interviews/{interview['id']}/report").status_code == 200


def finish_mission(client: TestClient, mission_id: int) -> dict:
    client.post(f"/missions/{mission_id}/start")
    client.post(f"/missions/{mission_id}/answer", json={"answer": "Réponse."})
    client.post(f"/missions/{mission_id}/decision", json={"choice": "A"})
    return client.post(f"/missions/{mission_id}/answer", json={"answer": "Réponse."}).json()


def test_new_account_starts_at_zero(client: TestClient) -> None:
    data = progress(client, register(client))
    assert data["xp"] == 0 and data["level"] == {"number": 1, "min_xp": 0, "next_xp": 100}
    assert data["badges_earned"] == 0 and len(data["badges"]) == len(gamification.BADGES)


def test_analysed_cv_gives_xp_and_badge(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Fake())
    data = progress(client, ready(client))
    assert data["xp"] == 20 and data["xp_details"]["cv"] == 20
    assert earned(data) == {"premier_cv"}


def test_interview_xp_depends_on_feedback(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Fake(averages=[3]))
    candidate_id = ready(client)
    finish_interview(client, candidate_id)
    data = progress(client, candidate_id)
    assert data["xp_details"]["interviews"] == 50 + 30  # terminé + moyenne 3/5 × 10
    assert "premier_entretien" in earned(data) and "excellence" not in earned(data)


def test_excellence_and_progression(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Fake(averages=[2, 4]))
    candidate_id = ready(client)
    finish_interview(client, candidate_id)
    finish_interview(client, candidate_id)
    badges = earned(progress(client, candidate_id))
    assert {"excellence", "progression"} <= badges


def test_explorer_polyglot_and_regular(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Fake(averages=[3, 3, 3]))
    candidate_id = ready(client)
    finish_interview(client, candidate_id)
    finish_interview(client, candidate_id, target_job="Comptable")
    client.patch(f"/candidates/{candidate_id}", json={"language": "en"})
    finish_interview(client, candidate_id)
    data = progress(client, candidate_id)
    assert {"explorateur", "polyglotte", "habitue"} <= earned(data)
    assert data["xp"] == 20 + 3 * (50 + 30)  # 260 XP
    assert data["level"] == {"number": 3, "min_xp": 250, "next_xp": 500}


def test_missions_give_xp_and_badges(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Fake(*[verdict(True, 80)] * 8))
    candidate_id = ready(client)
    game = client.post(f"/candidates/{candidate_id}/games", json={}).json()
    ids = [m["id"] for m in game["missions"]]

    finish_mission(client, ids[0])
    data = progress(client, candidate_id)
    assert data["xp_details"]["missions"] == 30 + round(80 * 0.4)
    assert "premiere_mission" in earned(data) and "evade" not in earned(data)

    finish_mission(client, ids[1])
    finish_mission(client, ids[2])
    assert "evade" in earned(progress(client, candidate_id))  # les 3 missions de la partie

    client.post(f"/missions/{ids[0]}/start")  # rejouer
    assert "perseverant" in earned(progress(client, candidate_id))


def test_unfinished_activity_gives_no_xp(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, Fake())
    candidate_id = ready(client)
    client.post(f"/candidates/{candidate_id}/interviews", json={"interview_type": "rh", "difficulty": "debutant"})
    game = client.post(f"/candidates/{candidate_id}/games", json={}).json()
    client.post(f"/missions/{game['missions'][0]['id']}/start")
    assert progress(client, candidate_id)["xp"] == 20  # seulement le CV


def test_other_account_cannot_see_progress(client: TestClient) -> None:
    candidate_id = register(client)
    register(client, username="intrus")
    assert client.get(f"/candidates/{candidate_id}/progress").status_code == 404


@pytest.mark.parametrize("xp,number,next_xp", [
    (0, 1, 100), (99, 1, 100), (100, 2, 250), (499, 3, 500), (500, 4, 900), (900, 5, None), (5000, 5, None),
])
def test_levels(xp: int, number: int, next_xp: int | None) -> None:
    level = gamification.level_for(xp)
    assert level["number"] == number and level["next_xp"] == next_xp

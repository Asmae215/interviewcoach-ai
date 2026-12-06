
"""
InterviewCoach AI
Test d'intégration du pipeline F4 + F5.
"""

from unittest.mock import patch
import pytest

from backend.ai.interview_pipeline import (
    generate_interview_report
)


class FakeRecruiter:
    """Simule un entretien terminé."""

    status = "completed"
    job_title = "Data Scientist junior"
    language = "français"
    session_id = "test-integration"

    history = [
        {
            "question": "Qu'est-ce qu'un CNN ?",
            "answer": "Un réseau de neurones convolutif.",
            "source_id": "ab-0509",
            "source_question": "What is a CNN?",
            "type": "principale"
        },
        {
            "question": "Qu'est-ce que SQL ?",
            "answer": "Un langage pour interroger des bases.",
            "source_id": "ab-0183",
            "source_question": "What is SQL?",
            "type": "principale"
        }
    ]


def fake_evaluation(**kwargs):
    """Simule une réponse de l'évaluateur IA."""

    return {
        "evaluation": {
            "scores": {
                "pertinence": 4,
                "clarte": 4,
                "argumentation": 3,
                "connaissances_techniques": 4
            },
            "points_forts": [
                "Réponse pertinente."
            ],
            "points_amelioration": [
                "Ajouter un exemple."
            ],
            "erreurs": [],
            "conseil": "Illustrer avec un cas concret."
        }
    }


def test_pipeline_complet():

    recruiter = FakeRecruiter()

    with patch(
        "backend.ai.interview_pipeline.evaluate_answer",
        side_effect=fake_evaluation
    ) as mock_evaluator:

        report = generate_interview_report(recruiter)

    assert mock_evaluator.call_count == 2
    assert report["nombre_reponses_evaluees"] == 2
    assert report["scores"]["score_global_sur_20"] == 15
    assert report["session_id"] == "test-integration"
    assert len(report["details_questions"]) == 2

    print("\nPIPELINE F4 + F5 : TEST RÉUSSI")
    print("Score global :", report["scores"]["score_global_sur_20"], "/20")


def test_entretien_non_termine():

    recruiter = FakeRecruiter()
    recruiter.status = "in_progress"

    with pytest.raises(ValueError):
        generate_interview_report(recruiter)

    print("\nENTRETIEN NON TERMINÉ : TEST RÉUSSI")


def test_historique_vide():

    recruiter = FakeRecruiter()
    recruiter.history = []

    with pytest.raises(ValueError):
        generate_interview_report(recruiter)

    print("\nHISTORIQUE VIDE : TEST RÉUSSI")

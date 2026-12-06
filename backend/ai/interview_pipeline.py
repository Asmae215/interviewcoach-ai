
"""
InterviewCoach AI - Pipeline F4 + F5

1. Récupérer les réponses de l'entretien.
2. Évaluer chaque réponse avec Groq.
3. Sauvegarder chaque évaluation.
4. Reprendre les évaluations déjà sauvegardées.
5. Générer le rapport final.
"""

import hashlib
import json
from pathlib import Path

from backend.ai.evaluator import evaluate_answer
from backend.ai.feedback import generate_feedback_report


def save_progress(path, session_id, signature, evaluations):
    """Sauvegarde les évaluations réalisées."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "session_id": session_id,
        "signature": signature,
        "evaluations": evaluations
    }

    # Écriture temporaire pour limiter le risque
    # de corruption du fichier de sauvegarde.
    temporary_path = path.with_suffix(".tmp")

    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    temporary_path.replace(path)


def generate_interview_report(recruiter, checkpoint_path=None):
    """
    Génère le rapport d'un entretien terminé.

    checkpoint_path :
    chemin facultatif pour sauvegarder et reprendre
    les évaluations.
    """

    # 1. Vérifier l'entretien
    if recruiter.status != "completed":
        raise ValueError(
            "L'entretien doit être terminé."
        )

    if not recruiter.history:
        raise ValueError(
            "Aucune réponse à évaluer."
        )

    # Identifier précisément l'entretien.
    # Une modification des réponses change la signature.
    signature_data = {
        "session_id": recruiter.session_id,
        "job_title": recruiter.job_title,
        "language": recruiter.language,
        "history": recruiter.history
    }

    signature = hashlib.sha256(
        json.dumps(
            signature_data,
            sort_keys=True,
            ensure_ascii=False
        ).encode("utf-8")
    ).hexdigest()

    evaluated_exchanges = []

    # 2. Reprendre les évaluations sauvegardées
    if checkpoint_path is not None:
        checkpoint_path = Path(checkpoint_path)

        if checkpoint_path.exists():

            with open(
                checkpoint_path, "r", encoding="utf-8"
            ) as file:
                saved = json.load(file)

            if (
                saved.get("session_id") != recruiter.session_id
                or saved.get("signature") != signature
            ):
                raise ValueError(
                    "La sauvegarde ne correspond pas "
                    "à cet entretien."
                )

            evaluated_exchanges = saved.get(
                "evaluations", []
            )

            if (
                not isinstance(evaluated_exchanges, list)
                or len(evaluated_exchanges) > len(recruiter.history)
            ):
                raise ValueError(
                    "Sauvegarde des évaluations invalide."
                )

            print(
                "Évaluations récupérées :",
                len(evaluated_exchanges)
            )

    # 3. Évaluer uniquement les réponses restantes
    start_index = len(evaluated_exchanges)

    for index in range(start_index, len(recruiter.history)):

        exchange = recruiter.history[index]

        print(
            f"Évaluation {index + 1}/"
            f"{len(recruiter.history)}"
        )

        result = evaluate_answer(
            question=exchange["question"],
            answer=exchange["answer"],
            job_title=recruiter.job_title,
            language=recruiter.language,
            question_type=exchange.get(
                "type", "technique"
            ),
            source_question=exchange.get(
                "source_question", ""
            )
        )

        evaluated_exchanges.append({
            **exchange,
            "evaluation": result["evaluation"]
        })

        # Sauvegarder immédiatement chaque résultat
        if checkpoint_path is not None:
            save_progress(
                path=checkpoint_path,
                session_id=recruiter.session_id,
                signature=signature,
                evaluations=evaluated_exchanges
            )

            print("Progression sauvegardée.")

    # 4. Générer le rapport final
    report = generate_feedback_report(
        evaluated_exchanges=evaluated_exchanges,
        job_title=recruiter.job_title,
        language=recruiter.language,
        session_id=recruiter.session_id
    )

    return report

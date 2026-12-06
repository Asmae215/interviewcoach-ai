
"""
InterviewCoach AI - Test réel du pipeline F4 + F5

Fonctionnalités :
1. Charger un entretien terminé.
2. Évaluer les réponses avec Groq.
3. Sauvegarder progressivement les évaluations.
4. Reprendre après une interruption.
5. Générer et sauvegarder le rapport final.
6. Gérer les erreurs HTTP de Groq.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import httpx

from backend.ai.interview_pipeline import (
    generate_interview_report
)


# ==========================================
# 1. CHEMINS DU PROJET
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]
HISTORY_DIR = BASE_DIR / "histories"


# ==========================================
# 2. CHARGER UN ENTRETIEN TERMINÉ
# ==========================================

def load_completed_interview():
    """Charge le dernier entretien terminé."""

    files = sorted(
        HISTORY_DIR.glob("interview_*.json"),
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    for file in files:

        with open(file, "r", encoding="utf-8") as f:
            data = json.load(f)

        if (
            data.get("status") == "completed"
            and data.get("history")
        ):
            print("Entretien trouvé :", file.name)

            return SimpleNamespace(**data)

    raise FileNotFoundError(
        "Aucun entretien terminé trouvé dans histories/."
    )


# ==========================================
# 3. GÉNÉRER LE RAPPORT FINAL
# ==========================================

def main():

    # Charger un entretien enregistré
    recruiter = load_completed_interview()

    print("\n=== INTERVIEWCOACH AI ===")
    print("Poste :", recruiter.job_title)
    print("Réponses :", len(recruiter.history))

    # Préparer le fichier de sauvegarde progressive
    checkpoint = (
        HISTORY_DIR
        / f"evaluations_{recruiter.session_id}.json"
    )

    print("\nGénération du rapport F5...")

    # Évaluer les réponses et sauvegarder
    # chaque résultat après sa génération.
    report = generate_interview_report(
        recruiter,
        checkpoint_path=checkpoint
    )

    # Enregistrer le rapport final
    output = (
        HISTORY_DIR
        / f"report_{recruiter.session_id}.json"
    )

    with open(output, "w", encoding="utf-8") as f:
        json.dump(
            report,
            f,
            ensure_ascii=False,
            indent=4
        )

    # Afficher le résultat
    print("\n" + "=" * 55)
    print("RAPPORT FINAL INTERVIEWCOACH AI")
    print("=" * 55)

    print(
        "Score global :",
        report["scores"]["score_global_sur_20"],
        "/20"
    )

    print(
        "Réponses évaluées :",
        report["nombre_reponses_evaluees"]
    )

    print("\nPoints forts :")
    for item in report["points_forts"]:
        print("-", item)

    print("\nAxes d'amélioration :")
    for item in report["axes_amelioration"]:
        print("-", item)

    print("\nErreurs identifiées :")
    for item in report["erreurs_identifiees"]:
        print("-", item)

    print("\nRecommandations :")
    for item in report["recommandations"]:
        print("-", item)

    print("\nRapport enregistré :", output)


# ==========================================
# 4. GESTION DES ERREURS GROQ
# ==========================================

if __name__ == "__main__":

    try:
        main()

    except httpx.HTTPStatusError as error:

        response = error.response

        print("\n=== ERREUR API GROQ ===")
        print("Code HTTP :", response.status_code)

        if response.status_code == 429:
            print(
                "La limite de requêtes ou de tokens "
                "de Groq a été atteinte."
            )
            print(
                "Les évaluations déjà sauvegardées "
                "pourront être réutilisées."
            )

        print("Détails :", response.text[:1000])

        print(
            "Délai avant réessai :",
            response.headers.get(
                "retry-after",
                "Non indiqué"
            )
        )

        print(
            "Tokens restants :",
            response.headers.get(
                "x-ratelimit-remaining-tokens",
                "Non indiqué"
            )
        )

    except (ValueError, FileNotFoundError) as error:

        print("\nErreur :", error)

    except httpx.RequestError as error:

        print("\nErreur de connexion à Groq :", error)

"""Gamification (F6, étape 15) : XP, niveaux et badges.

Tout est CALCULÉ à partir des données déjà enregistrées (CV, entretiens, avis, missions) :
pas de compteur à part, donc jamais de désynchronisation, et les activités passées comptent aussi.
"""

import json

from backend.models import Candidate
from backend.services.evaluator import CRITERIA

# XP gagnée par action
XP_CV = 20
XP_INTERVIEW = 50
XP_INTERVIEW_SCORE = 10  # par point de moyenne de l'avis (sur 5), donc jusqu'à +50
XP_MISSION = 30
XP_MISSION_SCORE = 0.4  # par point du meilleur score de mission (sur 100), donc jusqu'à +40

# Seuil d'XP de chaque niveau
LEVELS = [(1, 0), (2, 100), (3, 250), (4, 500), (5, 900)]

# Ordre d'affichage des badges (les libellés FR/EN sont dans l'interface)
BADGES = [
    "premier_cv", "premier_entretien", "habitue", "polyglotte", "explorateur",
    "excellence", "progression", "premiere_mission", "evade", "perseverant",
]


def report_average(interview) -> float | None:
    if interview.report is None or not interview.report.scores:
        return None
    scores = json.loads(interview.report.scores)
    return sum(scores[c] for c in CRITERIA) / len(CRITERIA)


def interview_job(interview) -> str:
    """Poste de l'entretien (comme dans l'historique), en minuscules pour comparer."""
    if interview.target_job:
        return interview.target_job.strip().casefold()
    state = json.loads(interview.state or "{}")
    return (state.get("target_job") or interview.candidate.target_job).strip().casefold()


def level_for(xp: int) -> dict:
    number, minimum = LEVELS[0]
    for level, threshold in LEVELS:
        if xp >= threshold:
            number, minimum = level, threshold
    following = next((t for level, t in LEVELS if level == number + 1), None)
    return {"number": number, "min_xp": minimum, "next_xp": following}


def compute_progress(candidate: Candidate) -> dict:
    """XP détaillée, niveau et badges du candidat."""
    analysed_cv = any(cv.analysis for cv in candidate.cvs)
    finished = sorted(
        (i for i in candidate.interviews if i.status == "terminee"), key=lambda i: (i.created_at, i.id)
    )
    averages = [a for a in (report_average(i) for i in finished) if a is not None]
    missions = [m for game in candidate.games for m in game.missions]
    done_missions = [m for m in missions if m.best_score is not None]

    details = {
        "cv": XP_CV if analysed_cv else 0,
        "interviews": len(finished) * XP_INTERVIEW + round(sum(averages) * XP_INTERVIEW_SCORE),
        "missions": len(done_missions) * XP_MISSION
        + round(sum(m.best_score for m in done_missions) * XP_MISSION_SCORE),
    }
    xp = sum(details.values())

    earned = {
        "premier_cv": analysed_cv,
        "premier_entretien": len(finished) >= 1,
        "habitue": len(finished) >= 3,
        "polyglotte": {i.language for i in finished} >= {"fr", "en"},
        "explorateur": len({interview_job(i) for i in finished}) >= 2,
        "excellence": any(a >= 4 for a in averages),
        "progression": len(averages) >= 2 and averages[-1] > averages[0],
        "premiere_mission": len(done_missions) >= 1,
        "evade": any(all(m.best_score is not None for m in g.missions) for g in candidate.games),
        "perseverant": any(m.plays >= 2 for m in missions),
    }
    return {
        "xp": xp,
        "xp_details": details,
        "level": level_for(xp),
        "badges": [{"id": badge, "earned": earned[badge]} for badge in BADGES],
        "badges_earned": sum(earned.values()),
    }

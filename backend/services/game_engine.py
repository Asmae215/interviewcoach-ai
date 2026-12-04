"""Moteur de l'Interview Escape Room (F3, étape 13).

Le squelette d'une mission est fixe et contrôlé ici (pas par le LLM) :
    énigme 1 → décision (A ou B) → énigme 2 de la branche choisie → dénouement de la branche.
Le LLM écrit seulement le contenu (scénario, personnages, énigmes) et juge les réponses libres.
Les fonctions apply_* ne font aucun appel réseau : elles calculent le nouvel état à partir de l'ancien.
"""

import copy
import json
from pathlib import Path

from backend.schemas import JudgeResult, MissionScript, Puzzle
from backend.services.cv_analyzer import LEVEL_LABELS
from backend.services.llm_utils import ask_json, strip_data_tags

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"

# Trois missions par partie, chacune avec un thème imposé pour garantir la variété
MISSION_KINDS = ("technique", "relationnel", "crise")
KIND_THEMES = {
    "fr": {
        "technique": "mission technique : résoudre un problème concret du métier en s'appuyant sur une "
                     "compétence ou un projet du CV",
        "relationnel": "mission relationnelle : gérer une situation avec un client, un collègue ou un manager "
                       "(communication, désaccord, explication)",
        "crise": "mission de crise : un imprévu urgent, où il faut prioriser, décider et justifier sous "
                 "contrainte de temps",
    },
    "en": {
        "technique": "technical mission: solve a concrete job problem using a skill or project from the CV",
        "relationnel": "people mission: handle a situation with a client, a colleague or a manager "
                       "(communication, disagreement, explanation)",
        "crise": "crisis mission: an urgent setback where you must prioritise, decide and justify under time "
                 "pressure",
    },
}

MAX_ATTEMPTS = 2  # essais par énigme avant de passer à la suite
HINT_PENALTY = 15  # points retirés à une énigme si l'indice a été demandé

MESSAGES = {
    "fr": {
        "reveal": "Ce qu'il fallait mentionner : {points}.",
        "hint": "Indice : {hint}",
        "choice": "Vous choisissez : {label}",
        "result_high": "Bilan : mission réussie, score {score}/100. Bravo !",
        "result_mid": "Bilan : mission en partie réussie, score {score}/100. Relisez les éléments attendus "
                      "et rejouez pour progresser.",
        "result_low": "Bilan : mission difficile, score {score}/100. Rejouez-la en vous aidant des éléments "
                      "attendus et des indices.",
    },
    "en": {
        "reveal": "What you needed to mention: {points}.",
        "hint": "Hint: {hint}",
        "choice": "You choose: {label}",
        "result_high": "Result: mission accomplished, score {score}/100. Well done!",
        "result_mid": "Result: mission partly accomplished, score {score}/100. Review the expected elements "
                      "and replay to improve.",
        "result_low": "Result: a tough mission, score {score}/100. Replay it using the expected elements "
                      "and the hints.",
    },
}

RESULT_HIGH = 70  # score à partir duquel la mission est « réussie »
RESULT_MID = 40   # en dessous : mission « difficile »

NARRATOR = "narrator"  # locuteurs particuliers du journal ; les autres sont des personnages
CANDIDATE = "candidate"


def load_prompt(name: str, language: str) -> str:
    return (PROMPTS_DIR / f"{name}_{language}.txt").read_text(encoding="utf-8")


def text(language: str, key: str, **values: str) -> str:
    return MESSAGES.get(language, MESSAGES["fr"])[key].format(**values)


# --- Écriture d'une mission par le LLM ---

def build_writer_message(
    kind: str, position: int, target_job: str, level: str, analysis: dict,
    language: str, previous_titles: list[str],
) -> str:
    useful = {key: analysis.get(key) for key in ("summary", "skills", "experiences", "education", "projects")}
    cv = strip_data_tags(json.dumps(useful, ensure_ascii=False, indent=1))
    level_label = LEVEL_LABELS.get(language, LEVEL_LABELS["fr"]).get(level, level)
    theme = KIND_THEMES.get(language, KIND_THEMES["fr"])[kind]
    if language == "en":
        previous = ", ".join(previous_titles) or "none"
        return (
            f"Target job: {target_job}\nCandidate level: {level_label}\n"
            f"Theme of mission {position} of 3: {theme}\n"
            f"Missions already written (do not repeat): {previous}\n\n"
            f"<cv_analysis>\n{cv}\n</cv_analysis>"
        )
    previous = ", ".join(previous_titles) or "aucune"
    return (
        f"Poste visé : {target_job}\nNiveau du candidat : {level_label}\n"
        f"Thème de la mission {position} sur 3 : {theme}\n"
        f"Missions déjà écrites (ne pas répéter) : {previous}\n\n"
        f"<cv_analysis>\n{cv}\n</cv_analysis>"
    )


def fix_characters(script: MissionScript) -> MissionScript:
    """Chaque énigme et la décision doivent être portées par un personnage de la mission."""
    names = [character.name for character in script.characters]

    def owned(item):
        return item if item.character in names else item.model_copy(update={"character": names[0]})

    return script.model_copy(update={
        "puzzle_1": owned(script.puzzle_1),
        "decision": owned(script.decision),
        "puzzle_2_a": owned(script.puzzle_2_a),
        "puzzle_2_b": owned(script.puzzle_2_b),
    })


def generate_script(
    kind: str, position: int, target_job: str, level: str, analysis: dict,
    language: str, previous_titles: list[str],
) -> MissionScript:
    """Fait écrire la mission par le LLM. Lève LLMError ou LLMJSONError."""
    script = ask_json(
        build_writer_message(kind, position, target_job, level, analysis, language, previous_titles),
        system=load_prompt("mission_writer", language),
        model=MissionScript,
        language=language,
        temperature=0.8,  # de la variété d'une partie à l'autre
    )
    return fix_characters(script)


# --- Correction d'une réponse libre par le LLM ---

def build_judge_message(script: MissionScript, puzzle: Puzzle, answer: str, language: str) -> str:
    points = "\n".join(f"- {point}" for point in puzzle.expected_points)
    safe_answer = strip_data_tags(answer)
    if language == "en":
        return (
            f"Mission context: {script.context}\nCharacter: {puzzle.character}\n"
            f"Puzzle: {puzzle.prompt}\nExpected elements:\n{points}\n\n"
            f"<answer>{safe_answer}</answer>"
        )
    return (
        f"Contexte de la mission : {script.context}\nPersonnage : {puzzle.character}\n"
        f"Énigme : {puzzle.prompt}\nÉléments attendus :\n{points}\n\n"
        f"<reponse>{safe_answer}</reponse>"
    )


def judge_answer(script: MissionScript, puzzle: Puzzle, answer: str, language: str) -> JudgeResult:
    """Fait corriger la réponse par le LLM. Lève LLMError ou LLMJSONError."""
    return ask_json(
        build_judge_message(script, puzzle, answer, language),
        system=load_prompt("mission_judge", language),
        model=JudgeResult,
        language=language,
        temperature=0.2,  # correction stable
    )


# --- Progression (sans appel réseau) ---

def new_state(script: MissionScript) -> dict:
    """Début (ou nouvelle partie) d'une mission : contexte puis première énigme."""
    return {
        "step": "enigme_1",
        "branch": None,
        "attempts": {"1": 0, "2": 0},
        "hints": {"1": False, "2": False},
        "scores": {"1": None, "2": None},
        "score": None,
        "log": [
            {"speaker": NARRATOR, "text": script.context},
            {"speaker": script.puzzle_1.character, "text": script.puzzle_1.prompt},
        ],
    }


def puzzle_key(state: dict) -> str | None:
    return {"enigme_1": "1", "enigme_2": "2"}.get(state["step"])


def current_puzzle(script: MissionScript, state: dict) -> Puzzle | None:
    if state["step"] == "enigme_1":
        return script.puzzle_1
    if state["step"] == "enigme_2":
        return script.puzzle_2_a if state["branch"] == "A" else script.puzzle_2_b
    return None


def compute_score(state: dict) -> int:
    """Score de la mission sur 100 : moyenne des deux énigmes, moins la pénalité des indices."""
    totals = []
    for key in ("1", "2"):
        value = (state["scores"][key] or 0) - (HINT_PENALTY if state["hints"][key] else 0)
        totals.append(max(0, value))
    return round(sum(totals) / len(totals))


def apply_answer(
    script: MissionScript, state: dict, answer: str, verdict: JudgeResult, language: str
) -> dict:
    """Enregistre une réponse jugée ; passe à la suite si l'énigme est résolue ou les essais épuisés."""
    new = copy.deepcopy(state)
    key = puzzle_key(new)
    puzzle = current_puzzle(script, new)
    new["attempts"][key] += 1
    new["scores"][key] = max(new["scores"][key] or 0, verdict.score)  # le meilleur essai compte
    new["log"].append({"speaker": CANDIDATE, "text": answer})
    new["log"].append({"speaker": puzzle.character, "text": verdict.feedback})

    if not verdict.solved and new["attempts"][key] < MAX_ATTEMPTS:
        return new  # encore un essai

    if not verdict.solved:  # essais épuisés : on montre ce qui était attendu, puis on avance
        points = " ; ".join(puzzle.expected_points)
        new["log"].append({"speaker": NARRATOR, "text": text(language, "reveal", points=points)})

    if key == "1":
        new["step"] = "decision"
        new["log"].append({"speaker": script.decision.character, "text": script.decision.situation})
    else:
        new["step"] = "terminee"
        ending = script.ending_a if new["branch"] == "A" else script.ending_b
        new["log"].append({"speaker": NARRATOR, "text": ending})
        new["score"] = compute_score(new)
        # Le dénouement raconte la suite du choix ; le bilan, lui, dépend du score réel
        key_result = (
            "result_high" if new["score"] >= RESULT_HIGH
            else "result_mid" if new["score"] >= RESULT_MID else "result_low"
        )
        new["log"].append({"speaker": NARRATOR, "text": text(language, key_result, score=str(new["score"]))})
    return new


def apply_hint(script: MissionScript, state: dict, language: str) -> dict:
    """Donne l'indice de l'énigme en cours (une seule fois, avec une pénalité sur son score)."""
    key = puzzle_key(state)
    if key is None or state["hints"][key]:
        return state
    new = copy.deepcopy(state)
    new["hints"][key] = True
    hint = current_puzzle(script, new).hint
    new["log"].append({"speaker": NARRATOR, "text": text(language, "hint", hint=hint)})
    return new


def apply_decision(script: MissionScript, state: dict, choice: str, language: str) -> dict:
    """Le choix du candidat oriente la suite : conséquence, puis énigme de la branche choisie."""
    new = copy.deepcopy(state)
    option = script.decision.option_a if choice == "A" else script.decision.option_b
    new["branch"] = choice
    new["log"].append({"speaker": CANDIDATE, "text": text(language, "choice", label=option.label)})
    new["log"].append({"speaker": script.decision.character, "text": option.consequence})
    new["step"] = "enigme_2"
    puzzle = current_puzzle(script, new)
    new["log"].append({"speaker": puzzle.character, "text": puzzle.prompt})
    return new


def player_view(script: MissionScript | None, state: dict | None) -> dict:
    """Ce que le joueur voit : jamais les points attendus ni le contenu de l'autre branche."""
    if script is None or state is None:
        return {"step": "a_demarrer"}
    view = {
        "step": state["step"],
        "context": script.context,
        "characters": [c.model_dump() for c in script.characters],
        "log": state["log"],
        "prompt": None,
        "hint_available": False,
        "attempts_left": 0,
        "score": state.get("score"),
    }
    puzzle = current_puzzle(script, state)
    if puzzle is not None:
        key = puzzle_key(state)
        view["prompt"] = {"type": "puzzle", "character": puzzle.character, "text": puzzle.prompt}
        view["hint_available"] = not state["hints"][key]
        view["attempts_left"] = MAX_ATTEMPTS - state["attempts"][key]
    elif state["step"] == "decision":
        view["prompt"] = {
            "type": "decision",
            "character": script.decision.character,
            "text": script.decision.situation,
            "options": [
                {"key": "A", "label": script.decision.option_a.label},
                {"key": "B", "label": script.decision.option_b.label},
            ],
        }
    return view

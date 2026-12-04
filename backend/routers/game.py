"""Routes de l'Interview Escape Room (F3, étape 13) : parties, missions, réponses, indices, décisions."""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Candidate, Game, Mission
from backend.routers.auth import get_current_candidate
from backend.routers.candidates import get_own_candidate
from backend.routers.interview import analysis_for_job, latest_cv_analysis
from backend.schemas import AnswerIn, DecisionIn, GameCreate, GameOut, MissionOut, MissionScript, MissionSummary
from backend.services import game_engine
from backend.services.llm import LLMError
from backend.services.llm_utils import LLM_ERROR_MESSAGES, LLMJSONError

router = APIRouter(tags=["game"])

MESSAGES: dict[str, dict[str, str]] = {
    "cv_required": {
        "fr": "Dépose ton CV et fais-le analyser avant de jouer.",
        "en": "Upload your CV and have it analysed before playing.",
    },
    "wrong_step": {
        "fr": "Cette action n'est pas possible à cette étape de la mission.",
        "en": "This action is not possible at this stage of the mission.",
    },
    **LLM_ERROR_MESSAGES,
}


def game_error(status_code: int, code: str, language: str) -> HTTPException:
    messages = MESSAGES[code]
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": messages.get(language, messages["fr"])},
    )


def get_game_or_404(db: Session, game_id: int, current: Candidate) -> Game:
    """Partie du candidat connecté ; celle d'un autre candidat donne 404."""
    game = db.get(Game, game_id)
    if game is None or game.candidate_id != current.id:
        raise HTTPException(status_code=404, detail="Partie introuvable")
    return game


def get_mission_or_404(db: Session, mission_id: int, current: Candidate) -> Mission:
    mission = db.get(Mission, mission_id)
    if mission is None or mission.game.candidate_id != current.id:
        raise HTTPException(status_code=404, detail="Mission introuvable")
    return mission


def load(mission: Mission) -> tuple[MissionScript | None, dict | None]:
    script = MissionScript.model_validate_json(mission.script) if mission.script else None
    state = json.loads(mission.state) if mission.state else None
    return script, state


def summary(mission: Mission) -> MissionSummary:
    return MissionSummary(
        id=mission.id, position=mission.position, kind=mission.kind, title=mission.title,
        status=mission.status, best_score=mission.best_score, plays=mission.plays,
    )


def mission_out(mission: Mission) -> MissionOut:
    script, state = load(mission)
    return MissionOut(**summary(mission).model_dump(), game_id=mission.game_id,
                      **game_engine.player_view(script, state))


def game_out(game: Game) -> GameOut:
    scores = [m.best_score for m in game.missions if m.best_score is not None]
    return GameOut(
        id=game.id, target_job=game.target_job, language=game.language, created_at=game.created_at,
        missions=[summary(m) for m in game.missions],
        completed=len(scores),
        average_score=round(sum(scores) / len(scores), 1) if scores else None,
    )


def save(mission: Mission, state: dict) -> None:
    mission.state = json.dumps(state, ensure_ascii=False)
    if state["step"] == "terminee":
        mission.status = "terminee"
        mission.best_score = max(mission.best_score or 0, state["score"])


@router.post("/candidates/{candidate_id}/games", response_model=GameOut, status_code=201)
def create_game(
    candidate_id: int,
    data: GameCreate,
    db: Session = Depends(get_db),
    current: Candidate = Depends(get_current_candidate),
):
    """Nouvelle partie de 3 missions (technique, relationnelle, crise) pour un poste visé."""
    candidate = get_own_candidate(candidate_id, current)
    language = candidate.language
    analysis = latest_cv_analysis(candidate)
    if analysis is None:  # CV bloquant, vérifié côté serveur, comme pour l'entretien
        raise game_error(409, "cv_required", language)

    target_job = data.target_job or candidate.target_job
    game = Game(
        candidate_id=candidate.id, target_job=target_job, language=language,
        cv_analysis=json.dumps(analysis_for_job(analysis, target_job), ensure_ascii=False),
    )
    for position, kind in enumerate(game_engine.MISSION_KINDS, start=1):
        game.missions.append(Mission(position=position, kind=kind))
    db.add(game)
    db.commit()
    db.refresh(game)
    return game_out(game)


@router.get("/candidates/{candidate_id}/games", response_model=list[GameOut])
def list_games(candidate_id: int, current: Candidate = Depends(get_current_candidate)):
    candidate = get_own_candidate(candidate_id, current)
    return [game_out(game) for game in sorted(candidate.games, key=lambda g: g.id)]


@router.get("/games/{game_id}", response_model=GameOut)
def read_game(game_id: int, db: Session = Depends(get_db), current: Candidate = Depends(get_current_candidate)):
    return game_out(get_game_or_404(db, game_id, current))


@router.delete("/games/{game_id}", status_code=204)
def delete_game(game_id: int, db: Session = Depends(get_db), current: Candidate = Depends(get_current_candidate)):
    db.delete(get_game_or_404(db, game_id, current))
    db.commit()


@router.get("/missions/{mission_id}", response_model=MissionOut)
def read_mission(
    mission_id: int, db: Session = Depends(get_db), current: Candidate = Depends(get_current_candidate)
):
    return mission_out(get_mission_or_404(db, mission_id, current))


@router.post("/missions/{mission_id}/start", response_model=MissionOut)
def start_mission(
    mission_id: int, db: Session = Depends(get_db), current: Candidate = Depends(get_current_candidate)
):
    """Lance la mission (le LLM l'écrit au premier lancement) ou la rejoue depuis le début."""
    mission = get_mission_or_404(db, mission_id, current)
    game = mission.game
    script, _ = load(mission)
    if script is None:
        previous = [m.title for m in game.missions if m.title]
        try:
            script = game_engine.generate_script(
                mission.kind, mission.position, game.target_job, game.candidate.level,
                json.loads(game.cv_analysis), game.language, previous,
            )
        except LLMError as err:
            raise game_error(503, "llm_unavailable", game.language) from err
        except LLMJSONError as err:
            raise game_error(502, "generation_failed", game.language) from err
        mission.script = script.model_dump_json()
        mission.title = script.title

    # Rejouer = même scénario, progression remise à zéro ; le meilleur score est conservé
    mission.state = json.dumps(game_engine.new_state(script), ensure_ascii=False)
    mission.status = "en_cours" if mission.best_score is None else "terminee"
    mission.plays += 1
    db.commit()
    db.refresh(mission)
    return mission_out(mission)


@router.post("/missions/{mission_id}/answer", response_model=MissionOut)
def answer_puzzle(
    mission_id: int,
    data: AnswerIn,
    db: Session = Depends(get_db),
    current: Candidate = Depends(get_current_candidate),
):
    mission = get_mission_or_404(db, mission_id, current)
    language = mission.game.language
    script, state = load(mission)
    if script is None or state is None or game_engine.puzzle_key(state) is None:
        raise game_error(409, "wrong_step", language)

    puzzle = game_engine.current_puzzle(script, state)
    try:
        verdict = game_engine.judge_answer(script, puzzle, data.answer, language)
    except LLMError as err:  # la réponse n'est pas enregistrée : le candidat peut la renvoyer
        raise game_error(503, "llm_unavailable", language) from err
    except LLMJSONError as err:
        raise game_error(502, "generation_failed", language) from err

    save(mission, game_engine.apply_answer(script, state, data.answer, verdict, language))
    db.commit()
    db.refresh(mission)
    return mission_out(mission)


@router.post("/missions/{mission_id}/hint", response_model=MissionOut)
def ask_hint(
    mission_id: int, db: Session = Depends(get_db), current: Candidate = Depends(get_current_candidate)
):
    mission = get_mission_or_404(db, mission_id, current)
    script, state = load(mission)
    if script is None or state is None or game_engine.puzzle_key(state) is None:
        raise game_error(409, "wrong_step", mission.game.language)
    save(mission, game_engine.apply_hint(script, state, mission.game.language))
    db.commit()
    db.refresh(mission)
    return mission_out(mission)


@router.post("/missions/{mission_id}/decision", response_model=MissionOut)
def make_decision(
    mission_id: int,
    data: DecisionIn,
    db: Session = Depends(get_db),
    current: Candidate = Depends(get_current_candidate),
):
    mission = get_mission_or_404(db, mission_id, current)
    script, state = load(mission)
    if script is None or state is None or state["step"] != "decision":
        raise game_error(409, "wrong_step", mission.game.language)
    save(mission, game_engine.apply_decision(script, state, data.choice, mission.game.language))
    db.commit()
    db.refresh(mission)
    return mission_out(mission)

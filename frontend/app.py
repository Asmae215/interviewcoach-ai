"""Interface Streamlit : connexion, entraînement (CV → analyse → entretien → avis), tableau de bord."""

import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st

import style
from errors import format_validation_errors
from texts import CRITERIA_COLORS, DIFFICULTIES, INTERVIEW_TYPES, LEVELS, TEXTS

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

# Doit être la toute première commande Streamlit de la page
st.set_page_config(page_title="InterviewCoach AI", page_icon="🎯", layout="centered")

# Avatars du chat
RECRUITER_AVATAR = "🧑‍💼"
CANDIDATE_AVATAR = "🙂"


# --- Déploiement sur Streamlit Community Cloud (étape 10) ---

def load_cloud_secrets() -> None:
    """Recopie les secrets de Streamlit Cloud dans les variables d'environnement lues par le backend."""
    try:
        for key, value in st.secrets.items():
            if isinstance(value, (str, int, float, bool)):
                os.environ.setdefault(key, str(value))
    except Exception:  # en local, pas de fichier .streamlit/secrets.toml : on utilise .env
        pass


@st.cache_resource
def start_embedded_api() -> bool:
    """Streamlit Cloud n'exécute qu'un processus : l'API FastAPI y démarre en arrière-plan.

    Elle écoute seulement 127.0.0.1 (jamais exposée sur internet). Lancée une seule fois
    par serveur grâce à st.cache_resource, même si plusieurs candidats se connectent.
    """
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)  # pour « import backend » depuis frontend/app.py
    import uvicorn

    from backend.main import app as api

    server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=8000, log_level="warning"))
    threading.Thread(target=server.run, daemon=True, name="api").start()
    for _ in range(40):  # au plus 20 s pour démarrer
        try:
            if requests.get(f"{API_URL}/health", timeout=1).status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(0.5)
    return False


load_cloud_secrets()
if os.getenv("EMBEDDED_API") == "1":
    start_embedded_api()


# --- Appels au backend ---

def reset_session() -> None:
    """Oublie tout (jeton, CV, entretien…) sauf la langue choisie."""
    for key in list(st.session_state.keys()):
        if key != "language":
            del st.session_state[key]


def call_api(method: str, path: str, t: dict, **kwargs) -> requests.Response | None:
    """Appelle le backend avec le jeton de connexion ; message clair s'il ne répond pas."""
    kwargs.setdefault("timeout", 30)
    token = st.session_state.get("token")
    if token:
        kwargs.setdefault("headers", {})["Authorization"] = f"Bearer {token}"
    try:
        response = requests.request(method, f"{API_URL}{path}", **kwargs)
    except requests.RequestException:
        st.error(t["api_down"])
        return None
    if response.status_code == 401 and token:  # session expirée : retour à la connexion
        reset_session()
        st.session_state.expired = True
        st.rerun()
    return response


def show_error(response: requests.Response) -> None:
    """Affiche le message d'erreur renvoyé par l'API."""
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = response.text
    if isinstance(detail, dict):
        detail = detail.get("message", detail)
    elif isinstance(detail, list):  # erreurs de validation Pydantic, traduites
        detail = format_validation_errors(detail, st.session_state.get("language", "fr"))
    st.error(str(detail))


def format_date(value: str, language: str) -> str:
    moment = datetime.fromisoformat(value)
    return moment.strftime("%d/%m/%Y %H:%M" if language == "fr" else "%Y-%m-%d %H:%M")


# --- Affichages réutilisés ---

def show_analysis(analysis: dict, t: dict) -> None:
    """Affiche l'analyse structurée du CV."""
    st.markdown(f"**{t['summary']}** : {analysis['summary']}")
    st.markdown(f"**{t['skills']}** : " + ", ".join(analysis["skills"]))
    st.markdown(f"**{t['experiences']}**")
    for exp in analysis["experiences"]:
        st.markdown(f"- {exp['title']} — {exp['organization']} {exp['period']}")
    st.markdown(f"**{t['education']}**")
    for edu in analysis["education"]:
        st.markdown(f"- {edu['degree']} — {edu['school']} {edu['year']}")
    if analysis["projects"]:
        st.markdown(f"**{t['projects']}**")
        for project in analysis["projects"]:
            st.markdown(f"- {project['name']} : {project['description']}")
    st.markdown(f"**{t['weaknesses']}**")
    for weakness in analysis["weaknesses"]:
        st.markdown(f"- {weakness}")


def show_report(report: dict, t: dict) -> None:
    """Affiche l'avis du recruteur : notes justifiées, conseils, reformulation."""
    st.warning(report["disclaimer"])

    columns = st.columns(5)
    columns[0].metric(t["average"], f"{report['average']}/5")
    for column, (key, label) in zip(columns[1:], t["criteria"].items()):
        column.metric(label, f"{report['scores'][key]['score']}/5")

    with st.container(border=True):
        for key, label in t["criteria"].items():
            item = report["scores"][key]
            style.criterion_line(label, item["score"], item["justification"])

    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown(f"**✨ {t['strengths']}**")
        for item in report["strengths"]:
            st.markdown(f"- {item}")
    with right, st.container(border=True):
        st.markdown(f"**🎯 {t['improvements']}**")
        for item in report["improvements"]:
            st.markdown(f"- {item}")

    weakest = report["weakest_answer"]
    with st.container(border=True):
        st.markdown(f"**🔁 {t['weakest']}**")
        st.markdown(f"**{t['question']}** : {weakest['question']}")
        st.markdown(f"**{t['answer']}** : {weakest['answer']}")
        st.markdown(f"**{t['why']}** : {weakest['why']}")
        st.info(f"**{t['improved']}** : {weakest['improved_answer']}")

    with st.container(border=True):
        st.markdown(f"**💬 {t['overall']}**")
        st.write(report["overall_feedback"])


def show_messages(messages: list[dict]) -> None:
    for message in messages:
        if message["role"] == "recruiter":
            bubble = st.chat_message("assistant", avatar=RECRUITER_AVATAR)
        else:
            bubble = st.chat_message("user", avatar=CANDIDATE_AVATAR)
        with bubble:
            st.write(message["content"])


# --- Page de connexion ---

def start_session(data: dict, t: dict) -> None:
    """Garde le jeton, puis recharge le dernier CV du candidat."""
    st.session_state.token = data["token"]
    st.session_state.candidate = data["candidate"]
    # Appliquée au prochain affichage (un widget ne peut pas changer après sa création)
    st.session_state.pending_language = data["candidate"]["language"]
    response = call_api("GET", f"/candidates/{data['candidate']['id']}/cvs", t)
    if response is not None and response.status_code == 200 and response.json():
        st.session_state.cv = response.json()[0]
    st.rerun()


def page_login(t: dict, language: str) -> None:
    if st.session_state.pop("expired", False):
        st.warning(t["session_expired"])
    style.features(t["features"])
    login_tab, register_tab = st.tabs([t["login_tab"], t["register_tab"]])

    with login_tab:
        with st.form("login"):
            username = st.text_input(t["username"])
            password = st.text_input(t["password"], type="password")
            if st.form_submit_button(t["login"]):
                payload = {"username": username, "password": password, "language": language}
                response = call_api("POST", "/auth/login", t, json=payload)
                if response is not None and response.status_code == 200:
                    start_session(response.json(), t)
                elif response is not None:
                    show_error(response)

    with register_tab:
        with st.form("register"):
            name = st.text_input(t["name"])
            username = st.text_input(t["username"], key="register_username")
            password = st.text_input(t["password"], type="password", key="register_password")
            job = st.text_input(t["job"])
            level = st.selectbox(t["level"], list(LEVELS[language]), format_func=LEVELS[language].get)
            if st.form_submit_button(t["register"]):
                payload = {
                    "name": name, "username": username, "password": password,
                    "target_job": job, "level": level, "language": language,
                }
                response = call_api("POST", "/auth/register", t, json=payload)
                if response is not None and response.status_code == 201:
                    start_session(response.json(), t)
                elif response is not None:
                    show_error(response)


# --- Page « S'entraîner » : CV → analyse → entretien → avis ---

def section_cv(t: dict) -> None:
    candidate = st.session_state.candidate
    with st.container(border=True):
        st.subheader(t["cv"])
        uploaded = st.file_uploader("PDF", type=["pdf"], label_visibility="collapsed")
        if uploaded is not None and st.button(t["send"]):
            files = {"file": (uploaded.name, uploaded.getvalue(), "application/pdf")}
            response = call_api("POST", f"/candidates/{candidate['id']}/cv", t, files=files)
            if response is not None and response.status_code == 201:
                st.session_state.cv = response.json()
                st.rerun()  # met à jour le parcours en étapes
            elif response is not None:
                show_error(response)

    if "cv" not in st.session_state:
        return

    with st.container(border=True):
        st.subheader(t["check"])
        cv = st.session_state.cv
        text = st.text_area("CV", cv["extracted_text"], height=320, label_visibility="collapsed")
        if st.button(t["save"]):
            response = call_api("PUT", f"/cvs/{cv['id']}/text", t, json={"text": text})
            if response is not None and response.status_code == 200:
                st.session_state.cv = response.json()
                st.success(t["saved"])
            elif response is not None:
                show_error(response)

    # Consentement puis analyse du CV par le LLM
    with st.container(border=True):
        st.subheader(t["analysis"])
        cv = st.session_state.cv
        st.info(t["consent_info"])
        consent = st.checkbox(t["consent"])
        if st.button(t["analyze"], disabled=not consent):
            with st.spinner(t["analyzing"]):
                response = call_api(
                    "POST", f"/cvs/{cv['id']}/analyze", t, json={"consent": consent}, timeout=120
                )
            if response is not None and response.status_code == 200:
                st.session_state.cv = response.json()
                st.rerun()  # met à jour le parcours en étapes
            elif response is not None:
                show_error(response)
        if cv.get("analysis"):
            show_analysis(cv["analysis"], t)


def section_report(interview: dict, t: dict) -> None:
    """Avis du recruteur : demandé automatiquement une fois, puis bouton « Réessayer »."""
    st.subheader(t["report"])
    report = st.session_state.get("report")
    if report is not None:
        show_report(report, t)
        return
    auto = not st.session_state.get("report_attempted")
    if auto or st.button(t["retry"]):
        st.session_state.report_attempted = True
        with st.spinner(t["evaluating"]):
            response = call_api("POST", f"/interviews/{interview['id']}/report", t, timeout=180)
        if response is not None and response.status_code == 200:
            st.session_state.report = response.json()
            st.rerun()
        elif response is not None:
            show_error(response)
        if auto:
            st.button(t["retry"])  # relance manuelle après un échec


def section_interview(t: dict, language: str) -> None:
    """Entretien : une question à la fois (le backend refuse aussi sans CV analysé)."""
    if not st.session_state.get("cv", {}).get("analysis"):
        return
    st.subheader(t["interview"])

    if "interview" not in st.session_state:
        with st.container(border=True):
            # Étape 12 : on peut s'entraîner pour un autre poste que celui du profil
            target_job = st.text_input(
                t["interview_job"], value=st.session_state.candidate["target_job"],
                max_chars=150, help=t["interview_job_help"],
            )
            left, right = st.columns(2)
            interview_type = left.selectbox(
                t["type"], list(INTERVIEW_TYPES[language]), format_func=INTERVIEW_TYPES[language].get
            )
            difficulty = right.selectbox(
                t["difficulty"], list(DIFFICULTIES[language]), index=1,
                format_func=DIFFICULTIES[language].get,
            )
            start = st.button(t["start"], type="primary")
        if start:
            with st.spinner(t["starting"]):
                response = call_api(
                    "POST", f"/candidates/{st.session_state.candidate['id']}/interviews", t,
                    json={"interview_type": interview_type, "difficulty": difficulty,
                          "target_job": target_job.strip() or None},
                    timeout=120,
                )
            if response is not None and response.status_code == 201:
                st.session_state.interview = response.json()
                st.rerun()
            elif response is not None:
                show_error(response)
        return

    interview = st.session_state.interview
    st.caption(t["interview_for"].format(job=interview.get("target_job", "")))
    st.progress(
        interview["question_number"] / interview["total_questions"],
        text=t["progress"].format(n=interview["question_number"], total=interview["total_questions"]),
    )
    show_messages(interview["messages"])

    if interview["status"] == "en_cours":
        answer = st.chat_input(t["your_answer"])
        if answer:
            with st.spinner(t["thinking"]):
                response = call_api(
                    "POST", f"/interviews/{interview['id']}/answers", t,
                    json={"answer": answer}, timeout=120,
                )
            if response is not None and response.status_code == 200:
                st.session_state.interview = response.json()
                st.rerun()
            elif response is not None:
                show_error(response)
                st.caption(t["not_sent"])
                st.code(answer, language=None)
        return

    st.success(t["finished"])
    section_report(interview, t)
    if st.button(t["new_interview"]):
        for key in ("interview", "report", "report_attempted"):
            st.session_state.pop(key, None)
        st.rerun()


def page_practice(t: dict, language: str) -> None:
    candidate = st.session_state.candidate
    cv = st.session_state.get("cv", {})
    interview = st.session_state.get("interview", {})
    style.stepper(t["steps"], [
        True,                                  # profil créé à l'inscription
        bool(cv),                              # CV déposé
        bool(cv.get("analysis")),              # CV analysé
        interview.get("status") == "terminee",  # entretien terminé
        "report" in st.session_state,          # avis reçu
    ])

    with st.container(border=True):
        st.subheader(t["profile"])
        st.markdown(
            f"**{candidate['name']}** — {candidate['target_job']} — "
            f"{LEVELS[language].get(candidate['level'], candidate['level'])}"
        )
    section_cv(t)
    # Le jeu est recommandé avant l'entretien, sans être obligatoire (cahier des charges, F3)
    if cv.get("analysis") and "interview" not in st.session_state:
        with st.container(border=True):
            st.markdown(t["game_recommend"])
            if st.button(t["go_game"], key="go_game"):
                st.session_state.pending_page = "game"
                st.rerun()
    section_interview(t, language)
    section_recent_history(t, language)


# --- Historique des entretiens (étapes 8 et 12) ---

def load_history(t: dict) -> list[tuple[int, dict]] | None:
    """Entretiens du candidat, numérotés du plus ancien au plus récent : [(numéro, ligne), …]."""
    candidate = st.session_state.candidate
    response = call_api("GET", f"/candidates/{candidate['id']}/interviews", t)
    if response is None:
        return None
    if response.status_code != 200:
        show_error(response)
        return None
    return list(enumerate(response.json(), start=1))


def history_table(rows: list[tuple[int, dict]], t: dict, language: str) -> pd.DataFrame:
    """Tableau lisible sans les couleurs : poste, type, difficulté, statut, notes."""
    return pd.DataFrame([
        {
            "#": number,
            t["date"]: format_date(row["created_at"], language),
            t["filter_job"]: row.get("target_job", ""),
            t["type"]: INTERVIEW_TYPES[language].get(row["interview_type"], row["interview_type"]),
            t["difficulty"]: DIFFICULTIES[language].get(row["difficulty"], row["difficulty"]),
            t["status"]: t["statuses"].get(row["status"], row["status"]),
            t["average"]: row["average"],
            **{label: (row["scores"] or {}).get(key) for key, label in t["criteria"].items()},
        }
        for number, row in rows
    ])


def section_recent_history(t: dict, language: str) -> None:
    """Les 5 derniers entretiens, directement sur la page « S'entraîner »."""
    rows = load_history(t)
    if not rows:
        return
    with st.container(border=True):
        st.subheader(t["recent_history"])
        latest = list(reversed(rows))[:5]
        columns = ["#", t["date"], t["filter_job"], t["type"], t["status"], t["average"]]
        st.dataframe(history_table(latest, t, language)[columns], hide_index=True, width="stretch")
        st.caption(t["recent_history_more"])


# --- Gamification : XP, niveau, badges (étape 15) ---

def load_progress(t: dict) -> dict | None:
    candidate = st.session_state.candidate
    response = call_api("GET", f"/candidates/{candidate['id']}/progress", t)
    if response is None or response.status_code != 200:
        return None
    return response.json()


def sidebar_progress(progress: dict, t: dict) -> None:
    """Niveau et barre d'XP dans la barre latérale ; notification pour chaque nouveau badge."""
    level = progress["level"]
    st.sidebar.markdown(
        f'<div class="ic-level">{t["level_line"].format(n=level["number"], name=t["levels"][level["number"]])}</div>',
        unsafe_allow_html=True,
    )
    if level["next_xp"] is None:
        st.sidebar.progress(1.0, text=t["xp_max"].format(xp=progress["xp"]))
    else:
        span = level["next_xp"] - level["min_xp"]
        ratio = (progress["xp"] - level["min_xp"]) / span
        st.sidebar.progress(min(max(ratio, 0.0), 1.0),
                            text=t["xp_line"].format(xp=progress["xp"], next=level["next_xp"]))

    earned = {b["id"] for b in progress["badges"] if b["earned"]}
    seen = st.session_state.get("seen_badges")
    if seen is not None:  # pas de notification au premier affichage (badges déjà gagnés)
        for badge_id in sorted(earned - seen):
            icon, name, _ = t["badge_list"][badge_id]
            st.toast(t["new_badge"].format(icon=icon, name=name), icon="🏅")
    st.session_state.seen_badges = earned


def section_progress(progress: dict, t: dict) -> None:
    """« Ma progression » : XP, niveau, badges gagnés et à débloquer."""
    st.subheader(t["my_progress"])
    level = progress["level"]
    columns = st.columns(3)
    columns[0].metric(t["xp"], progress["xp"])
    columns[1].metric(t["level"], f"{level['number']} · {t['levels'][level['number']]}")
    columns[2].metric(t["badges"], f"{progress['badges_earned']}/{len(progress['badges'])}")
    style.badge_grid(progress["badges"], t["badge_list"])
    st.caption(t["xp_from"].format(**progress["xp_details"]))


# --- Page « Tableau de bord » ---

def progress_charts(rows: list[tuple[int, dict]], t: dict, language: str) -> None:
    """Un petit graphique par critère (même échelle 0-5), pour éviter les courbes superposées."""
    data = pd.DataFrame(
        [{"session": number, "date": format_date(row["created_at"], language), **row["scores"]}
         for number, row in rows]
    )
    columns = st.columns(2)
    for index, ((key, label), color) in enumerate(zip(t["criteria"].items(), CRITERIA_COLORS)):
        chart = (
            alt.Chart(data, title=label, height=200)
            .mark_line(strokeWidth=2, color=color, point=alt.OverlayMarkDef(size=80, filled=True, color=color))
            .encode(
                x=alt.X("session:O", title=t["session"], axis=alt.Axis(labelAngle=0)),
                y=alt.Y(f"{key}:Q", title=t["score_axis"], scale=alt.Scale(domain=[0, 5]),
                        axis=alt.Axis(values=[1, 2, 3, 4, 5])),
                tooltip=[
                    alt.Tooltip("session:O", title=t["session"]),
                    alt.Tooltip("date:N", title=t["date"]),
                    alt.Tooltip(f"{key}:Q", title=label),
                ],
            )
        )
        columns[index % 2].altair_chart(chart, width="stretch")


def interview_detail(row: dict, t: dict) -> None:
    """Rapport (ou conversation) d'un entretien passé, et sa suppression."""
    interview_id = row["id"]
    if row["scores"]:
        response = call_api("GET", f"/interviews/{interview_id}/report", t)
        if response is not None and response.status_code == 200:
            show_report(response.json(), t)
    elif row["status"] == "terminee":
        st.info(t["no_report"])
        if st.button(t["retry"], key=f"report_{interview_id}"):
            with st.spinner(t["evaluating"]):
                response = call_api("POST", f"/interviews/{interview_id}/report", t, timeout=180)
            if response is not None and response.status_code == 200:
                st.rerun()
            elif response is not None:
                show_error(response)

    with st.expander(t["conversation"]):
        response = call_api("GET", f"/interviews/{interview_id}", t)
        if response is not None and response.status_code == 200:
            show_messages(response.json()["messages"])

    confirm = st.checkbox(t["confirm_delete"], key=f"confirm_interview_{interview_id}")
    if st.button(t["delete_interview"], disabled=not confirm, key=f"delete_interview_{interview_id}"):
        response = call_api("DELETE", f"/interviews/{interview_id}", t)
        if response is not None and response.status_code == 204:
            if st.session_state.get("interview", {}).get("id") == interview_id:
                for key in ("interview", "report", "report_attempted"):
                    st.session_state.pop(key, None)
            st.success(t["deleted"])
            st.rerun()


def section_cvs(t: dict, language: str) -> None:
    st.subheader(t["my_cvs"])
    candidate = st.session_state.candidate
    response = call_api("GET", f"/candidates/{candidate['id']}/cvs", t)
    if response is None or response.status_code != 200:
        return
    cvs = response.json()
    if not cvs:
        st.caption(t["no_cv"])
    for number, cv in enumerate(reversed(cvs), start=1):
        state = t["analyzed"] if cv["analysis"] else t["not_analyzed"]
        st.markdown(t["cv_item"].format(n=number, date=format_date(cv["created_at"], language), state=state))
        confirm = st.checkbox(t["confirm_delete"], key=f"confirm_cv_{cv['id']}")
        if st.button(t["delete_cv"], disabled=not confirm, key=f"delete_cv_{cv['id']}"):
            delete = call_api("DELETE", f"/cvs/{cv['id']}", t)
            if delete is not None and delete.status_code == 204:
                if st.session_state.get("cv", {}).get("id") == cv["id"]:
                    st.session_state.pop("cv", None)
                st.success(t["deleted"])
                st.rerun()


def page_dashboard(t: dict, language: str) -> None:
    st.header(t["dashboard"])
    progress = st.session_state.get("progress")
    if progress:
        section_progress(progress, t)
    rows = load_history(t)  # (numéro d'entretien, ligne), du plus ancien au plus récent
    if rows is None:
        return
    if not rows:
        st.info(t["no_interviews"])
    else:
        # Étape 12 : filtrer l'historique et la progression par poste visé
        jobs = sorted({row.get("target_job", "") for _, row in rows if row.get("target_job")})
        if len(jobs) > 1:
            choice = st.selectbox(
                t["filter_job"], [""] + jobs, format_func=lambda job: job or t["all_jobs"]
            )
            if choice:
                rows = [(number, row) for number, row in rows if row.get("target_job") == choice]

        st.subheader(t["progression"])
        scored = [(number, row) for number, row in rows if row["scores"]]
        if scored:
            progress_charts(scored, t, language)
        else:
            st.info(t["need_report"])

        # Tableau : la même information que les graphiques, lisible sans les couleurs
        st.subheader(t["history"])
        st.dataframe(history_table(rows, t, language), hide_index=True, width="stretch")

        labels = {
            row["id"]: f"{t['session']} {number} — {format_date(row['created_at'], language)} — "
            f"{row.get('target_job', '')} — "
            f"{INTERVIEW_TYPES[language].get(row['interview_type'], row['interview_type'])}"
            + (f" — {row['average']}/5" if row["average"] is not None else "")
            for number, row in rows
        }
        by_id = {row["id"]: row for _, row in rows}
        selected = st.selectbox(t["open"], list(reversed(list(by_id))), format_func=labels.get)
        interview_detail(by_id[selected], t)

    section_cvs(t, language)


# --- Page « Jeu » : Interview Escape Room (étapes 13 et 14) ---

CHARACTER_AVATARS = ["🧑‍💼", "👩‍💻", "🧑‍🔧"]


def open_mission(mission_id: int, action: str, t: dict) -> None:
    """Lance, rejoue ou reprend une mission, puis l'affiche."""
    if action == "resume":
        response = call_api("GET", f"/missions/{mission_id}", t)
    else:  # play ou replay : le scénariste écrit la mission au premier lancement
        with st.spinner(t["writing"]):
            response = call_api("POST", f"/missions/{mission_id}/start", t, timeout=180)
    if response is not None and response.status_code == 200:
        st.session_state.mission = response.json()
        st.rerun()
    elif response is not None:
        show_error(response)


def mission_action(mission_id: int, path: str, t: dict, spinner: str | None = None, **kwargs) -> None:
    """Envoie une action (réponse, indice, décision) et met à jour la mission affichée."""
    if spinner:
        with st.spinner(spinner):
            response = call_api("POST", f"/missions/{mission_id}/{path}", t, timeout=120, **kwargs)
    else:
        response = call_api("POST", f"/missions/{mission_id}/{path}", t, **kwargs)
    if response is not None and response.status_code == 200:
        st.session_state.mission = response.json()
        st.rerun()
    elif response is not None:
        show_error(response)


def show_mission_log(mission: dict, t: dict) -> None:
    """Le récit de la mission, sous forme de dialogue avec les personnages."""
    names = [c["name"] for c in mission.get("characters", [])]
    for line in mission.get("log", []):
        speaker = line["speaker"]
        if speaker == "candidate":
            bubble, label = st.chat_message("user", avatar=CANDIDATE_AVATAR), t["you"]
        elif speaker == "narrator":
            bubble, label = st.chat_message("assistant", avatar="📜"), t["narrator"]
        else:
            index = names.index(speaker) if speaker in names else 0
            bubble = st.chat_message("assistant", avatar=CHARACTER_AVATARS[index % len(CHARACTER_AVATARS)])
            label = speaker
        with bubble:
            st.markdown(f"**{label}**")
            st.write(line["text"])


def section_mission(t: dict) -> None:
    """Une mission en cours : récit, énigme (réponse libre + indice) ou décision, puis dénouement."""
    mission = st.session_state.mission
    kind = t["mission_kinds"].get(mission["kind"], mission["kind"])
    st.subheader(f"{kind} — {mission.get('title') or ''}")
    if mission.get("characters"):
        st.caption(t["characters"] + " : " + ", ".join(
            f"{c['name']} ({c['role']})" for c in mission["characters"]
        ))
    show_mission_log(mission, t)

    prompt = mission.get("prompt")
    if mission["step"] in ("enigme_1", "enigme_2") and prompt:
        with st.container(border=True):
            st.caption(t["attempts"].format(n=mission["attempts_left"]))
            with st.form(f"answer_{mission['id']}_{mission['step']}_{mission['attempts_left']}", clear_on_submit=True):
                text = st.text_area(t["game_answer"], height=140)
                sent = st.form_submit_button(t["send_answer"], type="primary")
            if sent and text.strip():
                mission_action(mission["id"], "answer", t, spinner=t["judging"], json={"answer": text.strip()})
            if mission.get("hint_available") and st.button(t["hint"], key=f"hint_{mission['id']}"):
                mission_action(mission["id"], "hint", t)

    elif mission["step"] == "decision" and prompt:
        with st.container(border=True):
            st.markdown(f"**{t['choose']}**")
            columns = st.columns(2)
            for column, option in zip(columns, prompt["options"]):
                if column.button(f"{option['key']} — {option['label']}", key=f"choice_{option['key']}",
                                 width="stretch"):
                    mission_action(mission["id"], "decision", t, json={"choice": option["key"]})

    elif mission["step"] == "terminee":
        st.success(t["mission_done"].format(score=mission.get("score"), best=mission.get("best_score")))
        if st.button(t["replay"], key=f"replay_{mission['id']}"):
            open_mission(mission["id"], "replay", t)

    if st.button(t["back_to_game"], key="back_to_game"):
        st.session_state.pop("mission", None)
        st.rerun()


def mission_cards(game: dict, t: dict) -> None:
    """Les 3 missions de la partie, avec leur état, leur meilleur score et un bouton."""
    columns = st.columns(3)
    for column, mission in zip(columns, game["missions"]):
        with column, st.container(border=True):
            st.markdown(f"**{t['mission_kinds'].get(mission['kind'], mission['kind'])}**")
            st.caption(mission["title"] or "—")
            st.caption(t["mission_statuses"].get(mission["status"], mission["status"]))
            if mission["best_score"] is not None:
                st.metric(t["best"], f"{mission['best_score']}/100")
            action = {"a_jouer": "play", "en_cours": "resume"}.get(mission["status"], "replay")
            if st.button(t[action], key=f"{action}_{mission['id']}", width="stretch"):
                open_mission(mission["id"], action, t)


def page_game(t: dict, language: str) -> None:
    st.header(t["game_title"])
    st.caption(t["game_intro"])
    if not st.session_state.get("cv", {}).get("analysis"):
        st.info(t["game_need_cv"])
        return

    if "mission" in st.session_state:
        section_mission(t)
        return

    candidate = st.session_state.candidate
    response = call_api("GET", f"/candidates/{candidate['id']}/games", t)
    if response is None or response.status_code != 200:
        return
    games = response.json()

    with st.expander(t["new_game"], expanded=not games):
        with st.form("new_game"):
            job = st.text_input(t["game_job"], value=candidate["target_job"], max_chars=150)
            if st.form_submit_button(t["create_game"], type="primary"):
                created = call_api("POST", f"/candidates/{candidate['id']}/games", t,
                                   json={"target_job": job.strip() or None})
                if created is not None and created.status_code == 201:
                    st.session_state.game_id = created.json()["id"]
                    st.rerun()
                elif created is not None:
                    show_error(created)

    if not games:
        return
    numbered = {game["id"]: (number, game) for number, game in enumerate(games, start=1)}
    ids = list(reversed(list(numbered)))  # la plus récente d'abord
    default = st.session_state.get("game_id")
    selected = st.selectbox(
        t["game_select"], ids, index=ids.index(default) if default in ids else 0,
        format_func=lambda game_id: t["game_label"].format(
            n=numbered[game_id][0], job=numbered[game_id][1]["target_job"],
            done=numbered[game_id][1]["completed"],
        ),
    )
    st.session_state.game_id = selected
    mission_cards(numbered[selected][1], t)


# --- Mise en page générale ---

if "pending_language" in st.session_state:  # langue du profil, après connexion
    st.session_state.language = st.session_state.pop("pending_language")
st.session_state.setdefault("language", "fr")
style.inject_css()
language = st.sidebar.radio(
    "Langue / Language", ["fr", "en"], format_func=str.upper, key="language", horizontal=True
)
t = TEXTS[language]
style.hero(t["tagline"])

if "token" not in st.session_state:
    page_login(t, language)
else:
    candidate = st.session_state.candidate
    # Changer la langue dans la barre latérale met aussi à jour le profil (backend)
    if candidate["language"] != language:
        response = call_api("PATCH", f"/candidates/{candidate['id']}", t, json={"language": language})
        if response is not None and response.status_code == 200:
            st.session_state.candidate = response.json()

    style.sidebar_brand(st.session_state.candidate["name"], t["logged_as"])
    # Gamification : calculée à chaque affichage, donc à jour après chaque entretien ou mission
    st.session_state.progress = load_progress(t)
    if st.session_state.progress:
        sidebar_progress(st.session_state.progress, t)
    if "pending_page" in st.session_state:  # bouton « Aller au jeu » (avant la création du menu)
        st.session_state.page = st.session_state.pop("pending_page")
    page_labels = {"practice": t["nav_practice"], "game": t["nav_game"], "dashboard": t["nav_dashboard"]}
    page = st.sidebar.radio(t["nav"], list(page_labels), format_func=page_labels.get, key="page")
    if st.sidebar.button(t["logout"]):
        call_api("POST", "/auth/logout", t)
        reset_session()
        st.rerun()

    # Droit à l'effacement : tout le compte et ses données, après confirmation
    with st.sidebar.expander(t["delete_account"]):
        st.caption(t["delete_account_info"])
        confirm = st.checkbox(t["delete_account_confirm"], key="confirm_delete_account")
        if st.button(t["delete_account"], disabled=not confirm, key="delete_account"):
            response = call_api("DELETE", f"/candidates/{st.session_state.candidate['id']}", t)
            if response is not None and response.status_code == 204:
                reset_session()
                st.rerun()
            elif response is not None:
                show_error(response)

    if page == "practice":
        page_practice(t, language)
    elif page == "game":
        page_game(t, language)
    else:
        page_dashboard(t, language)

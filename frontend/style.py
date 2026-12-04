"""Habillage visuel « sombre et élégant » : feuille de style et petits composants HTML.

Le thème de base (couleurs) est dans .streamlit/config.toml ; ici, on soigne les détails :
polices, en-tête, cartes, parcours en étapes, badges de notes.
Tout texte venant d'un utilisateur est échappé avant d'être inséré dans du HTML.
"""

from html import escape

import streamlit as st

GOLD = "#D4A853"
TURQUOISE = "#2EC4B6"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Playfair+Display:wght@600;700&display=swap');

html, body, p, label, input, textarea, button, li, [data-testid="stMarkdownContainer"] {
    font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
}
h1, h2, h3, [data-testid="stMetricValue"] {
    font-family: 'Playfair Display', Georgia, 'Times New Roman', serif !important;
    letter-spacing: 0.2px;
}
.block-container { padding-top: 2.2rem; max-width: 860px; }
[data-testid="stHeader"] { background: transparent; }

/* En-tête */
.ic-hero {
    padding: 26px 30px; border-radius: 18px; margin-bottom: 1.3rem;
    background:
        radial-gradient(circle at 0% 0%, rgba(212,168,83,0.20), transparent 55%),
        radial-gradient(circle at 100% 100%, rgba(46,196,182,0.12), transparent 50%),
        linear-gradient(135deg, #1A1D24, #12141A);
    border: 1px solid rgba(212,168,83,0.35);
}
.ic-hero h1 { margin: 0; padding: 0; font-size: 2.2rem; color: #F3EBDD !important; }
/* Classe dédiée : Streamlit enveloppe déjà le titre dans son propre <span> */
.ic-hero .ic-accent { color: #D4A853 !important; }
.ic-hero p { margin: 0.45rem 0 0; color: #B9B4AA; font-size: 1.02rem; }

/* Atouts sur la page de connexion */
.ic-features { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 1.3rem; }
@media (max-width: 680px) { .ic-features { grid-template-columns: 1fr; } }
.ic-feature { background: #1A1D24; border: 1px solid #2A2E38; border-radius: 14px; padding: 14px 16px; }
.ic-feature .icon { font-size: 1.3rem; }
.ic-feature b { display: block; color: #F3EBDD; margin: 4px 0 2px; }
.ic-feature span.txt { color: #A9A49A; font-size: 0.88rem; }

/* Parcours en étapes */
.ic-steps { display: flex; gap: 8px; flex-wrap: wrap; margin: 0.2rem 0 1.3rem; }
.ic-step {
    flex: 1; min-width: 110px; padding: 9px 12px; border-radius: 12px;
    background: #1A1D24; border: 1px solid #2A2E38; color: #8E8A82; font-size: 0.86rem;
}
.ic-step .num {
    display: inline-flex; width: 22px; height: 22px; border-radius: 50%; margin-right: 6px;
    align-items: center; justify-content: center; font-size: 0.76rem; font-weight: 600;
    background: #2A2E38; color: #B9B4AA;
}
.ic-step.done { color: #CFE9E6; border-color: rgba(46,196,182,0.45); }
.ic-step.done .num { background: #2EC4B6; color: #0F1117; }
.ic-step.current { color: #F3EBDD; border-color: #D4A853; box-shadow: inset 0 0 0 1px rgba(212,168,83,0.35); }
.ic-step.current .num { background: #D4A853; color: #0F1117; }

/* Cartes (st.container(border=True)) */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px !important; border-color: #2A2E38 !important; background: #14171D;
}

/* Boutons : contour doré, plein au survol */
.stButton > button, .stFormSubmitButton > button {
    border-radius: 10px; border: 1px solid #D4A853; color: #F3EBDD;
    background: transparent; font-weight: 500; transition: all 0.15s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover {
    background: #D4A853; color: #0F1117; border-color: #D4A853;
}
.stButton > button:disabled { border-color: #3A3E48; color: #6E6A62; }

/* Notes */
[data-testid="stMetric"] {
    background: #1A1D24; border: 1px solid #2A2E38; border-radius: 14px; padding: 12px 14px;
}
[data-testid="stMetricValue"] { color: #D4A853; }

/* Chat */
[data-testid="stChatMessage"] { background: #14171D; border: 1px solid #23262F; border-radius: 14px; }

/* Dépôt du CV */
[data-testid="stFileUploaderDropzone"] {
    background: #14171D; border: 1px dashed rgba(212,168,83,0.55); border-radius: 14px;
}

/* Barre latérale */
[data-testid="stSidebar"] { background: #12141A; border-right: 1px solid #23262F; }
.ic-brand { font-family: 'Playfair Display', Georgia, serif; font-size: 1.35rem; color: #F3EBDD; margin-bottom: 0.2rem; }
.ic-brand span { color: #D4A853; }
.ic-user { color: #A9A49A; font-size: 0.88rem; margin-bottom: 0.6rem; }

/* Gamification : badges gagnés (doré) ou à débloquer (grisés), texte toujours présent */
.ic-badges { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin: 0.4rem 0 1rem; }
@media (max-width: 680px) { .ic-badges { grid-template-columns: repeat(2, 1fr); } }
.ic-badge-card {
    border-radius: 14px; padding: 12px 10px; text-align: center; border: 1px solid #2A2E38;
    background: #14171D; font-size: 0.8rem; color: #8E8A82;
}
.ic-badge-card .icon { font-size: 1.6rem; display: block; filter: grayscale(1); opacity: 0.45; }
.ic-badge-card b { display: block; margin: 4px 0 2px; color: #B9B4AA; }
.ic-badge-card.earned { border-color: rgba(212,168,83,0.6); background: #1A1D24; color: #CFC8BB; }
.ic-badge-card.earned .icon { filter: none; opacity: 1; }
.ic-badge-card.earned b { color: #D4A853; }
.ic-level { color: #F3EBDD; font-weight: 600; margin-top: 0.4rem; }

/* Badges de notes (le chiffre est toujours écrit : la couleur n'est jamais seule) */
.ic-badge {
    display: inline-block; min-width: 42px; text-align: center; padding: 2px 10px;
    border-radius: 999px; font-size: 0.8rem; font-weight: 600; color: #0F1117; margin-right: 8px;
}
.ic-criterion { margin: 0.35rem 0; line-height: 1.5; }
.ic-criterion b { color: #F3EBDD; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(tagline: str) -> None:
    """En-tête : « Interview » en blanc, « Coach AI » en doré, puis l'accroche."""
    st.markdown(
        f'<div class="ic-hero"><h1>Interview<span class="ic-accent">Coach AI</span></h1>'
        f"<p>{escape(tagline)}</p></div>",
        unsafe_allow_html=True,
    )


def features(items: list[tuple[str, str, str]]) -> None:
    """Trois atouts (icône, titre, texte) affichés en cartes."""
    cards = "".join(
        f'<div class="ic-feature"><div class="icon">{icon}</div><b>{escape(title)}</b>'
        f'<span class="txt">{escape(text)}</span></div>'
        for icon, title, text in items
    )
    st.markdown(f'<div class="ic-features">{cards}</div>', unsafe_allow_html=True)


def stepper(labels: list[str], done: list[bool]) -> None:
    """Parcours : étapes faites (turquoise), étape en cours (doré), étapes à venir (gris)."""
    current = next((i for i, is_done in enumerate(done) if not is_done), None)
    steps = []
    for index, label in enumerate(labels):
        state = "done" if done[index] else ("current" if index == current else "")
        mark = "✓" if done[index] else str(index + 1)
        steps.append(
            f'<div class="ic-step {state}"><span class="num">{mark}</span>{escape(label)}</div>'
        )
    st.markdown(f'<div class="ic-steps">{"".join(steps)}</div>', unsafe_allow_html=True)


def score_color(score: float) -> str:
    """Couleur d'une note sur 5 : à travailler (corail), correct (doré), bien (turquoise)."""
    if score <= 2:
        return "#E8735A"
    if score < 4:
        return GOLD
    return TURQUOISE


def criterion_line(label: str, score: int, justification: str) -> None:
    """Un critère : badge coloré avec la note, nom du critère et justification."""
    st.markdown(
        f'<div class="ic-criterion"><span class="ic-badge" style="background:{score_color(score)}">'
        f"{score}/5</span><b>{escape(label)}</b> — {escape(justification)}</div>",
        unsafe_allow_html=True,
    )


def badge_grid(badges: list[dict], labels: dict) -> None:
    """Grille des badges : gagnés en doré, à débloquer en grisé, avec leur condition."""
    cards = []
    for badge in badges:
        icon, name, condition = labels.get(badge["id"], ("🏅", badge["id"], ""))
        state = "earned" if badge["earned"] else ""
        cards.append(
            f'<div class="ic-badge-card {state}"><span class="icon">{icon}</span>'
            f"<b>{escape(name)}</b>{escape(condition)}</div>"
        )
    st.markdown(f'<div class="ic-badges">{"".join(cards)}</div>', unsafe_allow_html=True)


def sidebar_brand(name: str, logged_as: str) -> None:
    st.sidebar.markdown(
        '<div class="ic-brand">Interview<span>Coach AI</span></div>'
        f'<div class="ic-user">{escape(logged_as.format(name=name))}</div>',
        unsafe_allow_html=True,
    )

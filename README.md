# InterviewCoach AI

Chatbot web qui joue le rôle d'un **recruteur**. Il analyse le CV du candidat, lui fait passer un entretien
personnalisé, puis donne un **avis justifié** et des **pistes d'amélioration**, en français ou en anglais.

Projet du cours d'IA générative textuelle — EMSI, 5ᵉ année IASD.

**Application en ligne :** https://interviewcoach-ai-avf9wf9vpcrn53bvhfugam.streamlit.app/

> Les scores sont pédagogiques : ils servent à s'entraîner et ne constituent pas une décision de recrutement.

## Fonctionnalités (V2)

Les huit fonctionnalités du cahier des charges sont réalisées.

| | Fonctionnalité | Ce que fait l'application |
|---|---|---|
| F1 | Profil + CV | Compte avec mot de passe hashé ; dépôt d'un CV **PDF obligatoire** (5 Mo max, nom UUID) ; PDF scanné, vide ou illisible détecté avec un message clair ; texte extrait corrigeable |
| F2 | Analyse du CV | Avec l'**accord** du candidat : compétences, expériences, formation, projets et lacunes par rapport au poste, en JSON validé ; compétences absentes du CV retirées |
| F3 | Interview Escape Room | Jeu **recommandé avant l'entretien, sans être obligatoire** : 3 missions (technique, relationnelle, crise) écrites par l'IA à partir du CV, avec personnages, 2 énigmes en réponse libre, une **décision à 2 branches** qui change la suite, indices, essais, rejouer ; les résultats **calibrent l'entretien** |
| F4 | Entretien | Type (RH, technique, comportemental, mixte) et difficulté (6, 7 ou 8 questions) ; **une question à la fois** ; relances selon les réponses ; questions qui citent le CV ; **poste visé au choix à chaque entretien** ; banque de questions pour les postes informatiques |
| F5 | Avis du recruteur | Grille fixe notée de 1 à 5 avec justification : pertinence, clarté, argumentation, connaissances techniques ; points forts, axes d'amélioration, reformulation de la réponse la plus faible, avis global |
| F6 | Gamification | **XP** (CV, entretiens, missions), **5 niveaux**, **10 badges**, notification à chaque nouveau badge ; calculés à partir des activités, donc rétroactifs |
| F7 | Tableau de bord | Historique complet (poste, type, difficulté, notes) avec **filtre par poste**, rapports passés, graphiques de progression par critère, badges, suppression d'un entretien, d'un CV ou **de tout le compte** ; chaque candidat ne voit que ses données |
| F8 | Déploiement | Streamlit Community Cloud + PostgreSQL Neon, en HTTPS et à coût zéro ; Dockerfile fourni |

## Architecture

```
Navigateur ──HTTPS──▶ Streamlit (frontend/app.py) ──HTTP local + jeton──▶ API FastAPI (backend/)
                                                                            │
                                         SQLAlchemy ◀───────────────────────┤
                          SQLite (local) / Neon PostgreSQL (prod)           │
                                                                            ▼
                                            services/llm.py ──▶ Gemini (principal) / Groq (secours)
```

Les diagrammes (cas d'utilisation, architecture, séquence d'un entretien, séquence d'une mission du jeu,
base de données) sont dans [`docs/diagrammes.md`](docs/diagrammes.md).

```
interviewcoach-ai/
├── backend/
│   ├── main.py              # application FastAPI + création des tables
│   ├── database.py          # SQLite en local, PostgreSQL si DATABASE_URL
│   ├── models.py            # candidates, cvs, interviews, messages, reports, sessions, games, missions
│   ├── schemas.py           # modèles Pydantic (entrées, sorties, JSON du LLM)
│   ├── routers/             # auth, candidates, cv, interview, reports, dashboard, game
│   ├── services/
│   │   ├── llm.py           # appel au modèle — un seul endroit, Gemini ou Groq
│   │   ├── llm_utils.py     # JSON + validation Pydantic + 2 réessais
│   │   ├── cv_parser.py     # extraction du texte du PDF
│   │   ├── cv_analyzer.py   # analyse du CV (F2)
│   │   ├── interviewer.py   # recruteur IA (F4), calibré par le jeu
│   │   ├── evaluator.py     # avis et améliorations (F5)
│   │   ├── game_engine.py   # Interview Escape Room (F3) : squelette fixe, scénariste et juge IA
│   │   ├── gamification.py  # XP, niveaux, badges (F6)
│   │   └── security.py      # mots de passe hashés, jetons de session
│   └── ai/                  # banque de questions et recruteur initial (Lina)
├── frontend/                # interface Streamlit (app.py, style.py, texts.py, errors.py)
├── prompts/                 # consignes du LLM en FR et EN (.txt)
├── tests/                   # tests pytest, CV fictifs, scénarios réels
├── docs/                    # cahier des charges, guide, diagrammes, rapports
├── Dockerfile, start.sh     # conteneur : API interne + Streamlit public
└── requirements.txt         # versions figées
```

## Installation en local (Windows, PowerShell)

Prérequis : Python 3.11 ou plus récent (testé avec 3.14) et Git.

```powershell
git clone https://github.com/Asmae215/interviewcoach-ai.git
cd interviewcoach-ai
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
code .env   # renseigner au moins une clé : GEMINI_API_KEY ou GROQ_API_KEY
```

Clés gratuites : [Google AI Studio](https://aistudio.google.com/apikey) pour Gemini et
[GroqCloud](https://console.groq.com/keys) pour Groq.

## Lancement

Deux terminaux PowerShell (environnement virtuel activé dans chacun) :

```powershell
# Terminal 1 — API (documentation interactive sur http://127.0.0.1:8000/docs)
uvicorn backend.main:app --reload
```

```powershell
# Terminal 2 — interface (s'ouvre sur http://localhost:8501)
streamlit run frontend/app.py
```

Avec Docker (une seule commande, l'API reste interne au conteneur) :

```powershell
docker build -t interviewcoach-ai .
docker run --rm -p 8501:8501 --env-file .env interviewcoach-ai
```

## Variables d'environnement

| Variable | Obligatoire | Rôle |
|---|---|---|
| `GEMINI_API_KEY` | au moins une des deux clés | Clé de l'API Google Gemini |
| `GROQ_API_KEY` | au moins une des deux clés | Clé de l'API Groq |
| `LLM_PROVIDER` | non (`gemini`) | Fournisseur principal ; l'autre sert de secours automatique |
| `GEMINI_MODEL` | non (`gemini-3.5-flash-lite`) | Modèle Gemini |
| `GROQ_MODEL` | non (`openai/gpt-oss-20b`) | Modèle Groq |
| `DATABASE_URL` | non (SQLite local) | Base PostgreSQL de production, par ex. Neon (`postgresql://…?sslmode=require`) |
| `API_URL` | non (`http://127.0.0.1:8000`) | Adresse de l'API vue par l'interface |
| `EMBEDDED_API` | non | `1` sur Streamlit Community Cloud : l'interface démarre elle-même l'API |

Les clés ne sont jamais dans le dépôt : `.env` en local, secrets de l'hébergeur en production.

## Tests

```powershell
pytest                              # 155 tests automatiques, LLM simulé, aucun appel réseau
python -m tests.manual_scenarios    # 5 entretiens réels avec le LLM -> docs/rapport_tests.md
python -m tests.manual_game         # jeu réel : 3 missions + partie complète (15 contrôles)
```

Résultats détaillés : [`docs/rapport_tests.md`](docs/rapport_tests.md) (V1) et
[`docs/rapport_tests_v2.md`](docs/rapport_tests_v2.md) (jeu, gamification, historique).
Autres scripts avec le vrai LLM : `tests/manual_cv_analysis.py`, `tests/manual_interview.py`,
`tests/manual_evaluation.py`.

## Déploiement (Streamlit Community Cloud + Neon)

1. Créer une base PostgreSQL gratuite sur [Neon](https://neon.tech) et copier sa *connection string*.
2. Sur [share.streamlit.io](https://share.streamlit.io) : **Create app** → dépôt `Asmae215/interviewcoach-ai`,
   branche `integration/lina-ai`, fichier `frontend/app.py`, Python 3.14.
3. Dans **Advanced settings → Secrets** (format TOML, valeurs entre guillemets) :
   ```toml
   EMBEDDED_API = "1"
   LLM_PROVIDER = "gemini"
   GEMINI_API_KEY = "..."
   GROQ_API_KEY = "..."
   DATABASE_URL = "postgresql://...?sslmode=require"
   ```
4. **Deploy**. Chaque `git push` sur la branche met l'interface à jour. Quand le **backend** change
   (dossier `backend/`, `requirements.txt`), faire **Manage app → ⋮ → Reboot app** : l'API intégrée ne
   recharge son code qu'au redémarrage. Les nouvelles tables et colonnes sont créées automatiquement.

## Dépannage

| Symptôme | Cause et solution |
|---|---|
| « Received no response from server » ou page « Zzzz » | L'application gratuite s'est mise en veille : cliquer sur le bouton de réveil et attendre environ 1 minute. |
| « Internal Server Error » sur toutes les actions | Une dépendance indirecte a changé lors d'une réinstallation (cas réel : `opentelemetry-api` 1.46.0 incompatible avec FastAPI 0.164). Elle est désormais figée dans `requirements.txt` ; lire le journal (**Manage app**) pour en repérer une autre. |
| `CERTIFICATE_VERIFY_FAILED` en local | Un antivirus qui inspecte le HTTPS (Avast, par exemple) utilise son propre certificat racine. Créer un fichier qui concatène `certifi.where()` et ce certificat, puis le désigner avec `$env:REQUESTS_CA_BUNDLE` — sans jamais désactiver la vérification. |

## Sécurité et confidentialité

- Le CV n'est envoyé au LLM qu'après l'**accord explicite** du candidat, vérifié côté serveur.
- Le texte du CV et les réponses du candidat sont traités comme des **données, jamais comme des instructions**
  (règle écrite dans chaque consigne, balises protégées contre l'injection).
- Mots de passe hashés (PBKDF2-SHA256), jetons de session stockés sous forme d'empreinte, données isolées par
  candidat (les données d'un autre compte renvoient 404).
- Bouton **« Supprimer mon compte »** (avec confirmation) : efface ses CV (fichiers compris), entretiens,
  rapports, parties du jeu et sessions.
- Dans le jeu, les réponses attendues et le contenu de l'autre branche ne sont **jamais envoyés au navigateur**.

## Documents

- [Cahier des charges](docs/cahier_des_charges.pdf) et [guide de projet](docs/guide_projet.pdf)
- [Diagrammes](docs/diagrammes.md)
- [Rapport de tests V1](docs/rapport_tests.md) et [rapport de tests V2](docs/rapport_tests_v2.md)
- [Rapport final](docs/rapport_final.md)
- [Scénario de démonstration](docs/scenario_demo.md)
- [Suivi des étapes](PROGRESS.md)

## Équipe

Asmae Sadik et Lina — EMSI, 5ᵉ année IASD.

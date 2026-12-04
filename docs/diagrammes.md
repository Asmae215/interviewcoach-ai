# Diagrammes — InterviewCoach AI

Les diagrammes demandés par le guide (étape 11), mis à jour pour la V2 (étape 16 : jeu F3, gamification F6,
poste visé par entretien). Ils sont écrits en Mermaid : GitHub les affiche directement sous forme de schémas.

## 1. Cas d'utilisation

```mermaid
flowchart LR
    candidat(["👤 Candidat"])
    llm(["🤖 LLM gratuit<br/>Gemini / Groq"])

    subgraph app["InterviewCoach AI (V2)"]
        uc1["Créer un compte / se connecter"]
        uc2["Renseigner son profil<br/>(poste visé, niveau, langue)"]
        uc3["Déposer son CV PDF<br/>et corriger le texte extrait"]
        uc4["Donner son accord puis<br/>faire analyser son CV"]
        uc9["Jouer à l'Interview Escape Room<br/>(3 missions, indices, rejouer)"]
        uc5["Passer un entretien pour un poste<br/>(type, difficulté, 6 à 8 questions)"]
        uc6["Recevoir l'avis du recruteur<br/>et des améliorations"]
        uc7["Consulter son historique,<br/>sa progression, XP et badges"]
        uc8["Supprimer un entretien, un CV<br/>ou tout son compte"]
    end

    candidat --- uc1
    candidat --- uc2
    candidat --- uc3
    candidat --- uc4
    candidat --- uc9
    candidat --- uc5
    candidat --- uc6
    candidat --- uc7
    candidat --- uc8
    uc4 -. analyse .- llm
    uc9 -. "missions et correction" .- llm
    uc5 -. questions .- llm
    uc6 -. évaluation .- llm
    uc9 -. "prérequis : CV analysé" .-> uc4
    uc5 -. "prérequis : CV analysé" .-> uc4
    uc9 -. "recommandé avant, calibre" .-> uc5
```

## 2. Architecture

```mermaid
flowchart TB
    nav["🌐 Navigateur du candidat<br/>(ordinateur ou téléphone)"]

    subgraph cloud["Streamlit Community Cloud (HTTPS, gratuit)"]
        direction TB
        ui["Interface Streamlit<br/>frontend/app.py"]
        subgraph api["API FastAPI — 127.0.0.1:8000, non exposée"]
            routes["routers/<br/>auth · candidates · cv · interview · reports · dashboard · game"]
            services["services/<br/>cv_parser · cv_analyzer · interviewer · evaluator<br/>game_engine · gamification · security"]
            llm["services/llm.py<br/>point d'appel unique au LLM"]
            banque["Banque de questions de Lina<br/>backend/ai/question_selector.py"]
            prompts["prompts/*.txt<br/>consignes FR / EN"]
        end
    end

    neon[("Neon PostgreSQL<br/>(SQLite en local)")]
    gemini["Google Gemini<br/>(fournisseur principal)"]
    groq["Groq<br/>(secours automatique)"]

    nav -- HTTPS --> ui
    ui -- "HTTP local + jeton" --> routes
    routes --> services
    services --> banque
    services --> prompts
    services --> llm
    routes -- SQLAlchemy --> neon
    llm -- "HTTPS, JSON validé par Pydantic" --> gemini
    llm -. "si quota ou panne" .-> groq
```

## 3. Séquence d'un entretien

```mermaid
sequenceDiagram
    actor C as Candidat
    participant UI as Interface Streamlit
    participant API as API FastAPI
    participant DB as Base de données
    participant LLM as LLM (Gemini / Groq)

    C->>UI: Choisit le type et la difficulté
    UI->>API: POST /candidates/{id}/interviews
    API->>DB: Dernier CV analysé ?
    alt aucun CV analysé
        API-->>UI: 409 « Dépose ton CV et fais-le analyser »
    else CV analysé
        API->>LLM: Consigne + analyse du CV (données balisées)
        LLM-->>API: {"action": "next", "question": "…"}
        API->>DB: Entretien + 1ʳᵉ question
        API-->>UI: Question 1/N
    end

    loop jusqu'à N questions (6, 7 ou 8 selon la difficulté)
        C->>UI: Répond
        UI->>API: POST /interviews/{id}/answers
        API->>LLM: Analyse du CV + tout l'historique
        LLM-->>API: Relance (une au plus par question) ou question suivante
        API->>DB: Réponse + nouvelle question
        API-->>UI: Question suivante
    end

    C->>UI: Répond à la dernière question
    UI->>API: POST /interviews/{id}/answers
    API->>DB: Statut « terminée » + message de clôture
    UI->>API: POST /interviews/{id}/report
    API->>LLM: Toutes les réponses + grille fixe (1 à 5)
    LLM-->>API: Notes justifiées, points forts, axes, reformulation, avis
    API->>DB: Rapport
    API-->>UI: Avis + « scores pédagogiques, pas une décision de recrutement »
```

## 4. Séquence d'une mission du jeu (Interview Escape Room)

Le squelette est fixe et contrôlé par le backend (`services/game_engine.py`) ; le LLM écrit seulement le
contenu et corrige les réponses libres.

```mermaid
sequenceDiagram
    actor C as Candidat
    participant UI as Interface Streamlit
    participant API as API FastAPI
    participant DB as Base de données
    participant LLM as LLM (Gemini / Groq)

    C->>UI: Crée une partie (poste visé)
    UI->>API: POST /candidates/{id}/games
    API->>DB: CV analysé ? puis partie + 3 missions (technique, relationnelle, crise)
    C->>UI: Jouer la mission 1
    UI->>API: POST /missions/{id}/start
    API->>LLM: Scénariste : CV + poste + thème imposé
    LLM-->>API: Scénario JSON (contexte, personnages, énigmes, décision, 2 branches, 2 fins)
    API->>DB: Scénario + progression (énigme 1)
    API-->>UI: Contexte + énigme 1 (sans les réponses attendues)

    loop Énigme 1 (2 essais au plus, indice possible)
        C->>UI: Réponse libre
        UI->>API: POST /missions/{id}/answer
        API->>LLM: Juge : énigme + éléments attendus + réponse balisée
        LLM-->>API: résolue ?, score sur 100, retour du personnage
    end
    API-->>UI: Décision : option A ou B
    C->>UI: Choisit B
    UI->>API: POST /missions/{id}/decision
    API-->>UI: Conséquence + énigme 2 de la branche B
    C->>UI: Réponse libre à l'énigme 2B
    UI->>API: POST /missions/{id}/answer
    API->>LLM: Juge
    API->>DB: Fin de la branche B + bilan selon le score réel + meilleur score
    API-->>UI: Dénouement, bilan, score
    Note over API,DB: Le meilleur score calibre ensuite l'entretien<br/>pour le même poste, et rapporte de l'XP (F6)
```

## 5. Modèle de la base de données

```mermaid
erDiagram
    CANDIDATES ||--o{ CVS : "dépose"
    CANDIDATES ||--o{ INTERVIEWS : "passe"
    CANDIDATES ||--o{ SESSIONS : "se connecte"
    CANDIDATES ||--o{ GAMES : "joue"
    INTERVIEWS ||--o{ MESSAGES : "contient"
    INTERVIEWS ||--o| REPORTS : "reçoit"
    GAMES ||--|{ MISSIONS : "contient 3"

    CANDIDATES {
        int id PK
        string username UK "identifiant de connexion"
        string password_hash "PBKDF2-SHA256, jamais en clair"
        string name
        string target_job
        string level "etudiant | junior | confirme"
        string language "fr | en"
        datetime created_at
    }
    CVS {
        int id PK
        int candidate_id FK
        string file_path "nom UUID, jamais le nom d'origine"
        text extracted_text "corrigeable par le candidat"
        text analysis "JSON validé par Pydantic"
        datetime created_at
    }
    INTERVIEWS {
        int id PK
        int candidate_id FK
        string target_job "poste visé pour cet entretien"
        string interview_type "rh | technique | comportemental | mixte"
        string difficulty "debutant | intermediaire | avance"
        string language
        string status "en_cours | terminee"
        text state "progression JSON + copie de l'analyse du CV"
        datetime created_at
    }
    MESSAGES {
        int id PK
        int interview_id FK
        string role "recruiter | candidate"
        text content
        int position
    }
    REPORTS {
        int id PK
        int interview_id FK
        text scores "notes par critère (tableau de bord)"
        text summary "avis global"
        text improvements "axes d'amélioration"
        text details "rapport complet JSON"
        datetime created_at
    }
    SESSIONS {
        int id PK
        int candidate_id FK
        string token_hash UK "empreinte SHA-256 du jeton"
        datetime created_at
        datetime expires_at "7 jours"
    }
    GAMES {
        int id PK
        int candidate_id FK
        string target_job "poste visé pour la partie"
        string language
        text cv_analysis "copie de l'analyse du CV"
        datetime created_at
    }
    MISSIONS {
        int id PK
        int game_id FK
        int position "1, 2 ou 3"
        string kind "technique | relationnel | crise"
        string title
        text script "scénario JSON écrit par le LLM"
        text state "progression JSON : étape, branche, essais, indices"
        string status "a_jouer | en_cours | terminee"
        int best_score "sur 100"
        int plays "parties jouées"
        datetime created_at
    }
```

Supprimer un candidat supprime en cascade ses CV (fichiers compris), entretiens, messages, rapports, parties,
missions et sessions. L'XP, les niveaux et les badges (F6) ne sont pas stockés : ils sont **calculés** à partir
de ces tables (`services/gamification.py`).

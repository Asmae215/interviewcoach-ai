# Scénario de démonstration — InterviewCoach AI (moins de 10 minutes)

Objectif du guide (étape 11) : une démonstration sans erreur en moins de 10 minutes, répétée plusieurs fois,
avec un CV fictif prêt.

## Préparation (la veille, puis 10 minutes avant)

| Quand | Action |
|---|---|
| La veille | Créer un compte de démo (ex. `demo.yasmine`, poste « Data Scientist », niveau Junior, FR) et y faire **3 entretiens complets jusqu'à l'avis** (le 1ᵉʳ avec des réponses courtes, le 3ᵉ avec des réponses détaillées) : les graphiques montreront 3 points et une progression |
| La veille | Sur le même compte, page **Jeu** : créer une partie et **jouer 1 ou 2 missions jusqu'au bout** (badges « Première mission », XP visible), puis **lancer une autre mission sans y répondre** : son scénario est écrit et l'ouverture sera instantanée pendant la démo |
| La veille | Avoir sur le bureau `tests/fixtures/cv_data_scientist_fr.pdf` (CV fictif de « Yasmine Alaoui ») et `tests/fixtures/cv_scanne.pdf` |
| 10 min avant | Ouvrir l'URL publique : si l'application dormait, elle se réveille (quelques dizaines de secondes) |
| 10 min avant | Se connecter avec le compte de démo pour vérifier que tout répond |
| 10 min avant | Garder ce document ouvert pour copier-coller les réponses |

URL : https://interviewcoach-ai-avf9wf9vpcrn53bvhfugam.streamlit.app/

## Déroulé minuté

| Temps | Étape | À montrer et à dire |
|---|---|---|
| 0:00 – 0:45 | Présentation | Le problème (se préparer seul aux entretiens) et la solution : un recruteur IA qui part du CV et donne un avis justifié. Application publique, en HTTPS, à coût zéro. |
| 0:45 – 1:30 | F1 — Compte | Onglet « Créer un compte » avec un **nouvel** identifiant (ex. `demo2`). Montrer au passage qu'un identifiant `1` affiche « Identifiant : au moins 3 caractères ». |
| 1:30 – 2:30 | F1 — CV | Déposer `cv_scanne.pdf` : message « le PDF est probablement scanné ». Puis déposer `cv_data_scientist_fr.pdf` : le texte extrait s'affiche et reste modifiable. |
| 2:30 – 3:15 | F2 — Analyse | Montrer le texte d'information et la **case de consentement** (le bouton est grisé tant qu'elle n'est pas cochée). Cocher, analyser : compétences, expériences, formation, projets, points à renforcer. |
| 3:15 – 5:45 | F4 — Entretien | Type **Technique**, difficulté **Débutant** (6 questions), poste visé laissé vide (poste du profil). Répondre avec les réponses ci-dessous. Faire remarquer : une question à la fois, la barre « Question n sur 6 », les questions qui citent le CV (BankData, XGBoost…), la **relance** après la réponse vague. |
| 5:45 – 6:45 | F5 — Avis | L'avis s'affiche seul : mention pédagogique, 4 notes avec justifications, points forts, axes d'amélioration, réponse la plus faible et sa reformulation, avis global. |
| 6:45 – 8:15 | F3 — Escape Room | Page **Jeu (Escape Room)** du compte de démo : partie déjà créée, ouvrir une mission (scénario déjà écrit, donc sans attente). Montrer le récit avec les personnages, une réponse libre corrigée par le personnage, l'**indice**, le **choix A/B**, puis le dénouement et le bilan. Dire que les scores calibrent l'entretien pour le même poste. |
| 8:15 – 9:15 | F6 + F7 — Progression | Barre latérale : niveau et barre d'XP. **Tableau de bord** : historique avec le poste et le filtre par poste, graphiques par critère, ouverture d'un rapport passé, section « Ma progression » (badges gagnés et à débloquer). |
| 9:15 – 10:00 | Conclusion | Sécurité (consentement, CV et réponses traités comme des données, mots de passe hashés, données isolées, suppression du compte), tests (155 automatiques, 5 entretiens réels, jeu réel 15/15, temps de correction sous 10 s), huit fonctionnalités du cahier des charges réalisées. |

## Réponses préparées pour l'entretien (CV de Yasmine Alaoui)

Les questions dépendent du LLM : choisir la réponse la plus proche du thème posé.

1. **Présentation / parcours**
   > Je termine le master Intelligence Artificielle et Science des Données de l'EMSI. J'ai fait un stage de six mois chez BankData sur la détection de fraude, et je cherche un poste de data scientist pour mettre des modèles en production.

2. **Réponse volontairement vague (pour montrer la relance)**
   > J'ai utilisé XGBoost.

3. **Relance sur XGBoost / la fraude**
   > Les fraudes représentaient environ 0,5 % des transactions. J'ai comparé le sous-échantillonnage, SMOTE et le paramètre scale_pos_weight d'XGBoost, avec une validation croisée stratifiée, et j'ai suivi le rappel plutôt que l'accuracy. Le rappel a gagné 12 points.

4. **Question technique (métriques, surapprentissage, SQL…)**
   > Avec des classes déséquilibrées, l'accuracy est trompeuse : je regarde le rappel, la précision et l'aire sous la courbe précision-rappel. Contre le surapprentissage, j'utilise la validation croisée, la régularisation et des courbes d'apprentissage.

5. **Projet (tweets en darija, prévision d'électricité)**
   > Pour la classification de tweets en darija, j'ai adapté un modèle BERT. La difficulté était le mélange d'alphabets latin et arabe : j'ai normalisé l'écriture avant l'entraînement, puis j'ai analysé les erreurs par classe.

6. **Motivation / projet professionnel**
   > Je veux rejoindre une équipe qui met des modèles en production, progresser en MLOps et travailler au contact des équipes métier, comme avec l'équipe risques chez BankData.

## Plan de secours

| Problème | Réaction |
|---|---|
| L'application en ligne ne répond pas | Lancer la version locale (voir le README : deux terminaux `uvicorn` et `streamlit`), préparée à l'avance |
| Message « Le service d'IA est indisponible ou son quota gratuit est atteint » | Expliquer le mécanisme (Gemini puis Groq en secours, message clair), réessayer après quelques secondes, puis montrer le compte de démo déjà rempli |
| Génération lente | Commenter pendant l'attente ce que reçoit le LLM : l'analyse du CV et tout l'historique |

## Répétitions

| Date | Durée | Problèmes rencontrés |
|---|---|---|
| | | |
| | | |
| | | |

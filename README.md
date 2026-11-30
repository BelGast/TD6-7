# OpenStudy — Traitement et analyse de questionnaires

Projet de TD (MIASH M1 — Développement logiciel) permettant de définir des questionnaires (JSON), d'ingérer et d'anonymiser des réponses (CSV/Excel), de calculer des scores normalisés, de les stocker dans une base SQLite et d'afficher des statistiques.

Le projet fonctionne avec **Python 3.11+** en s'appuyant uniquement sur la bibliothèque standard (aucune dépendance externe requise).

## Structure du projet

- `src/`
  - `fct_domaine.py` : anonymisation, validation des réponses et calcul des scores.
  - `ingestion.py` : chargement et validation des questionnaires JSON et des réponses CSV / XLSX.
  - `pdf_questionnaire.py` : génération de questionnaires PDF imprimables (depuis JSON ou SQLite).
- `conception/`
  - `schema.sql` : schéma relationnel SQLite (`utilisateur`, `questionnaire`, `question`, `valeur`, `question_valeur`, `participant`, `repond`).
- `data/`
  - `sommeil.json` : exemple de définition de questionnaire (*Sommeil et bien-être*).
  - `reponses_sommeil_exemple.csv` : jeu de données d'exemple prêt à l'emploi.
- `tests/`
  - `test_projet.py` : tests unitaires et d'intégration bout en bout (`unittest`).
- `docs/` : sujets de TD et backlog Excel (`TD1`, `TD4`).
- `archives_budget/` : scripts SQLite d'un autre exercice de cours (`create_db.py`, `query_db.py`) conservés à part.
- Scripts principaux à la racine :
  - `init_db.py` : initialise `data/plateforme.db` à partir de `conception/schema.sql`.
  - `charger_vers_db.py` : importe un fichier de réponses et un questionnaire JSON en base SQLite.
  - `traite_reponses.py` : traite un fichier de réponses et exporte `reponses_anonymisees_scorees.csv`.
  - `statistiques_questionnaire.py` : affiche les statistiques globales, par genre et par tranche d'âge.
  - `generer_pdf.py` : génère un fichier PDF imprimable pour remplir un questionnaire sur papier.

## Utilisation rapide

Depuis la racine du projet :

```bash
# 1. Initialiser la base de données SQLite
python init_db.py

# 2. Charger le questionnaire et les réponses d'exemple
python charger_vers_db.py data/reponses_sommeil_exemple.csv data/sommeil.json

# 3. Afficher les statistiques (mode interactif ou avec l'ID du questionnaire)
python statistiques_questionnaire.py 1

# 4. Traitement direct vers CSV (sans base de données)
python traite_reponses.py data/reponses_sommeil_exemple.csv data/sommeil.json

# 5. Générer un PDF imprimable (depuis un JSON ou un ID en base)
python generer_pdf.py --json data/sommeil.json -o data/sommeil_papier.pdf
python generer_pdf.py --id 1 -o data/questionnaire_1_papier.pdf

# 6. Lancer les tests
python -m unittest discover -s tests -v
```

# AGENTS.md — Consignes pour les agents de code (OpenStudy / TD6-7)

## Contexte du dépôt
Dépôt collaboratif du projet **OpenStudy** (gestion, passation, export et analyse de questionnaires).
Chaque fonctionnalité est développée sur une branche dédiée puis relue avant fusion dans `main` (voir `aRendre.md`).

## Conventions techniques
- **Langage** : Python 3.11+ (bibliothèque standard uniquement, aucune dépendance externe requise).
- **Encodage** : UTF-8 pour tous les fichiers source, JSON et SQL (`cp1252` / WinAnsi côté PDF pour les accents français).
- **SQLite** : toujours activer `PRAGMA foreign_keys = ON;` et fermer explicitement les connexions (`contextlib.closing`) pour éviter les verrous de fichiers sous Windows.
- **Structure du projet** :
  - `conception/schema.sql` : schéma relationnel SQLite (`utilisateur`, `questionnaire`, `question`, `valeur`, `question_valeur`, `participant`, `repond`).
  - `src/fct_domaine.py` : anonymisation (`anonymiser`), validation (`valider_reponse`) et calcul des scores normalisés (`score_response`).
  - `src/ingestion.py` : chargement et validation des questionnaires JSON et des réponses CSV / XLSX.
  - `src/pdf_questionnaire.py` & `generer_pdf.py` : génération de questionnaires PDF imprimables (depuis JSON ou ID SQLite).
  - `init_db.py`, `charger_vers_db.py`, `traite_reponses.py`, `statistiques_questionnaire.py` : scripts CLI du pipeline complet.
  - `data/sommeil.json` & `data/reponses_sommeil_exemple.csv` : définition et jeu d'exemple de référence.
  - `tests/test_projet.py` : tests unitaires et d'intégration (`unittest`).

## Commandes de vérification
Avant tout commit ou fusion, exécuter depuis la racine du dépôt :
```bash
python -m unittest discover -s tests -v
```
Exemples d'utilisation :
```bash
python init_db.py
python charger_vers_db.py data/reponses_sommeil_exemple.csv data/sommeil.json
python statistiques_questionnaire.py 1
python traite_reponses.py data/reponses_sommeil_exemple.csv data/sommeil.json
python generer_pdf.py --json data/sommeil.json -o sommeil_papier.pdf
```

from contextlib import closing
import getpass
import os
import sqlite3
import sys
from datetime import datetime

# Importation de vos fonctions existantes
from src.fct_domaine import anonymiser, score_response, valider_reponse
from src.ingestion import charger_questionnaire, charger_reponses


def charger_dans_base_de_donnees(
    fichier_reponses: str,
    fichier_questions: str,
    db_path: str = "data/plateforme.db",
) -> int:
    """
    Charge un questionnaire JSON et un fichier de réponses (CSV/Excel) dans la base SQLite.
    Crée le questionnaire et l'utilisateur connecté s'ils n'existent pas.
    Calcule les scores et enregistre les participants et leurs réponses.
    """
    # 1. Chargement et validation préalable via vos fonctions existantes
    print(f"Chargement du questionnaire : {fichier_questions}")
    questionnaire_data = charger_questionnaire(fichier_questions)

    print(f"Chargement des réponses : {fichier_reponses}")
    reponsesbrutes = charger_reponses(fichier_reponses)

    # 2. Identification de l'utilisateur connecté sur la machine
    try:
        nom_utilisateur = getpass.getuser()
    except Exception:
        nom_utilisateur = os.environ.get("USER", os.environ.get("USERNAME", "admin_inconnu"))

    print(f"Utilisateur système détecté : {nom_utilisateur}")

    # 3. Connexion à la base de données SQLite
    if not os.path.exists(db_path):
        print(f"Erreur : La base de données '{db_path}' n'existe pas. Veuillez lancer 'init_db.py' d'abord.")
        return 0

    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.cursor()

        # A. Vérifier / Créer l'utilisateur dans la table `utilisateur`
        cursor.execute("SELECT id_utilisateur FROM utilisateur WHERE nom = ?", (nom_utilisateur,))
        res_user = cursor.fetchone()
        
        if res_user:
            id_utilisateur = res_user[0]
        else:
            # On insère l'utilisateur système par défaut
            cursor.execute("""
                INSERT INTO utilisateur (nom, prénom, email, rôle)
                VALUES (?, ?, ?, ?)
            """, (nom_utilisateur, "Système", f"{nom_utilisateur}@plateforme.local", "chercheur"))
            id_utilisateur = cursor.lastrowid
            print(f"-> Utilisateur '{nom_utilisateur}' créé en base (ID: {id_utilisateur}).")

        # B. Vérifier / Créer le `questionnaire`
        titre_q = questionnaire_data["titre"]
        cursor.execute("SELECT id_questionnaire FROM questionnaire WHERE titre = ?", (titre_q,))
        res_q = cursor.fetchone()

        if res_q:
            id_questionnaire = res_q[0]
            print(f"-> Le questionnaire '{titre_q}' existe déjà en base (ID: {id_questionnaire}).")
        else:
            date_creation = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("""
                INSERT INTO questionnaire (titre, visibilité, date_creation, id_utilisateur)
                VALUES (?, ?, ?, ?)
            """, (titre_q, "public", date_creation, id_utilisateur))
            id_questionnaire = cursor.lastrowid
            print(f"-> Questionnaire '{titre_q}' inséré en base (ID: {id_questionnaire}).")

            # Insertion des questions et de la banque de valeurs
            for q_id, q_def in questionnaire_data["questions"].items():
                libelle_q = q_def["libellé"]
                type_q = q_def["type"]
                pond = q_def["pondération"]
                inverse = 1 if q_def.get("inversé", False) else 0

                # Gestion des min/max (pour le type numérique ou autres)
                min_val, max_val = None, None
                if type_q == "numerique" and "intervalle" in q_def:
                    min_val, max_val = q_def["intervalle"]

                cursor.execute("""
                    INSERT INTO question (libellé, type, min, max, pondération, inversé, id_questionnaire)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (libelle_q, type_q, min_val, max_val, pond, inverse, id_questionnaire))
                id_question = cursor.lastrowid

                # Si c'est un choix multiple, alimenter la banque de valeurs (`valeur`) et la liaison (`question_valeur`)
                if type_q == "choix_multiple" and "réponses_possibles" in q_def:
                    for val_lib, val_score in q_def["réponses_possibles"].items():
                        # Insérer dans la banque de valeurs (ignore si existe déjà grâce à la clé primaire composite)
                        cursor.execute("""
                            INSERT OR IGNORE INTO valeur (libellé, score)
                            VALUES (?, ?)
                        """, (val_lib, float(val_score)))

                        # Lier la question à la valeur
                        cursor.execute("""
                            INSERT OR IGNORE INTO question_valeur (id_question, valeur_libellé, valeur_score)
                            VALUES (?, ?, ?)
                        """, (id_question, val_lib, float(val_score)))

        # C. Traitement et insertion des réponses des participants
        print("Traitement et insertion des réponses des participants...")
        nb_inseres = 0

        for idx, reponse_brute in enumerate(reponsesbrutes):
            # Anonymisation et validation via vos fonctions métier
            reponse_anonymisee = anonymiser(reponse_brute)
            if not valider_reponse(reponse_anonymisee, questionnaire_data["questions"]):
                print(f"  [Avertissement] Réponse ligne {idx + 1} invalide, ignorée.")
                continue

            score_total = score_response(reponse_anonymisee, questionnaire_data["questions"])
            
            general = reponse_anonymisee.get("general", {})
            age = general.get("age")
            genre = general.get("sexe") # ou 'genre' selon votre CSV
            commentaire = general.get("commentaire")

            # Insertion du participant anonyme lié à ce questionnaire
            cursor.execute("""
                INSERT INTO participant (age, genre, score_total, commentaire, id_questionnaire, id_utilisateur)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (age, genre, score_total, commentaire, id_questionnaire, id_utilisateur))
            id_participant = cursor.lastrowid

            # Insertion des réponses détaillées dans la table `repond`
            reponses_details = reponse_anonymisee.get("reponses", {})
            date_reponse = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            for q_id, val_reponse in reponses_details.items():
                if q_id not in questionnaire_data["questions"]:
                    continue
                # Retrouver l'id_question correspondant au libellé dans la base
                libelle_question_visee = questionnaire_data["questions"][q_id]["libellé"]

                cursor.execute("""
                    SELECT id_question FROM question 
                    WHERE id_questionnaire = ? AND libellé = ?
                """, (id_questionnaire, libelle_question_visee))
                res_q_db = cursor.fetchone()

                if res_q_db:
                    id_q_db = res_q_db[0]
                    cursor.execute("""
                        INSERT OR REPLACE INTO repond (id_participant, id_question, valeur, date_heure)
                        VALUES (?, ?, ?, ?)
                    """, (id_participant, id_q_db, str(val_reponse), date_reponse))

            nb_inseres += 1

        conn.commit()
        print(f"Succès : {nb_inseres} participant(s) et leurs réponses ont été chargés en base de données.")
        return nb_inseres

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python charger_vers_db.py <chemin_vers_reponses.csv/xlsx> <chemin_vers_questions.json>")
        sys.exit(1)

    fichier_rep = sys.argv[1]
    fichier_qst = sys.argv[2]
    charger_dans_base_de_donnees(fichier_rep, fichier_qst)
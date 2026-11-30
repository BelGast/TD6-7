from contextlib import closing
import os
import sqlite3
import sys


def initialiser_base_de_donnees(
    db_path: str = "data/plateforme.db",
    schema_path: str = "conception/schema.sql",
) -> bool:
    """Initialise la base de données SQLite à partir du script schema.sql."""
    # Vérification préalable de la présence du script SQL de création des tables
    if not os.path.exists(schema_path):
        print(f"Erreur : Le fichier de schéma est introuvable à l'emplacement '{schema_path}'.")
        return False

    # Création automatique du dossier cible (ex: data/) s'il n'existe pas encore
    dossier_db = os.path.dirname(db_path)
    if dossier_db:
        os.makedirs(dossier_db, exist_ok=True)

    print(f"Initialisation de la base de données '{db_path}' à partir de '{schema_path}'...")

    try:
        # Ouverture et fermeture garantie de la connexion (utile sous Windows)
        with closing(sqlite3.connect(db_path)) as connexion, connexion:
            connexion.execute("PRAGMA foreign_keys = ON;")
            with open(schema_path, "r", encoding="utf-8") as f:
                script_sql = f.read()
            connexion.executescript(script_sql)

        print("Succès : La base de données a été initialisée avec succès !")
        return True

    except sqlite3.Error as e:
        print(f"Erreur SQLite lors de l'initialisation : {e}")
        return False
    except Exception as e:
        print(f"Une erreur inattendue est survenue : {e}")
        return False


if __name__ == "__main__":
    db = sys.argv[1] if len(sys.argv) >= 2 else "data/plateforme.db"
    schema = sys.argv[2] if len(sys.argv) >= 3 else "conception/schema.sql"
    ok = initialiser_base_de_donnees(db_path=db, schema_path=schema)
    if not ok:
        sys.exit(1)

from contextlib import closing
import os
import sqlite3
import statistics
import sys
from collections import defaultdict


TRANCHES_AGE = [
    ("< 25 ans", 0, 24),
    ("25-34 ans", 24, 34),
    ("35-49 ans", 34, 49),
    ("50-64 ans", 49, 64),
    ("65 ans et +", 64, 120),
]


def _calculer_agregats(valeurs: list[float]) -> dict:
    """Calcule nombre, moyenne, médiane, min, max et écart-type (ddof=1)."""
    n = len(valeurs)
    if n == 0:
        return {"Nombre": 0, "Moyenne": None, "Médiane": None, "Min": None, "Max": None, "Écart_type": None}
    return {
        "Nombre": n,
        "Moyenne": statistics.mean(valeurs),
        "Médiane": statistics.median(valeurs),
        "Min": min(valeurs),
        "Max": max(valeurs),
        "Écart_type": statistics.stdev(valeurs) if n > 1 else 0.0,
    }


def _formater_tableau(entetes: list[str], lignes: list[list[str]]) -> str:
    """Formate un tableau texte aligné sans dépendance externe."""
    largeurs = [len(h) for h in entetes]
    for ligne in lignes:
        for i, cell in enumerate(ligne):
            largeurs[i] = max(largeurs[i], len(cell))

    def fmt_row(row_vals: list[str]) -> str:
        return "  ".join(
            val.ljust(largeurs[i]) if i == 0 else val.rjust(largeurs[i])
            for i, val in enumerate(row_vals)
        )

    sortie = [fmt_row(entetes)]
    sortie.extend(fmt_row(ligne) for ligne in lignes)
    return "\n".join(sortie)


def _fmt_num(val) -> str:
    return f"{val:.2f}" if val is not None else "NaN"


def _tranche_age(age: int) -> str | None:
    for label, borne_min, borne_max in TRANCHES_AGE:
        if borne_min < age <= borne_max:
            return label
    return None


def afficher_statistiques(db_path: str = "data/plateforme.db", id_questionnaire: int | None = None) -> None:
    """Affiche les statistiques globales, par genre et par tranche d'âge d'un questionnaire."""
    if not os.path.exists(db_path):
        print(f"Erreur : La base de données '{db_path}' est introuvable.")
        print("Veuillez d'abord initialiser la base et y charger des données.")
        return

    with closing(sqlite3.connect(db_path)) as conn:
        questionnaires = conn.execute(
            "SELECT id_questionnaire, titre, date_creation FROM questionnaire ORDER BY id_questionnaire"
        ).fetchall()

    if not questionnaires:
        print("Aucun questionnaire n'est présent dans la base de données.")
        return

    ids_disponibles = {q[0]: q[1] for q in questionnaires}

    if id_questionnaire is None:
        print("\n--- Questionnaires disponibles ---")
        for q_id, titre, date_creation in questionnaires:
            print(f"[{q_id}] {titre} (Créé le {date_creation})")

        choix = input("\nEntrez l'ID du questionnaire à analyser : ")
        try:
            id_q_choisi = int(choix)
        except ValueError:
            print("Erreur : Veuillez entrer un identifiant numérique valide.")
            return
    else:
        id_q_choisi = id_questionnaire

    if id_q_choisi not in ids_disponibles:
        print(f"Erreur : Aucun questionnaire ne correspond à l'ID {id_q_choisi}.")
        return

    with closing(sqlite3.connect(db_path)) as conn:
        participants = conn.execute(
            """
            SELECT age, genre, score_total
            FROM participant
            WHERE id_questionnaire = ? AND score_total IS NOT NULL
            """,
            (id_q_choisi,),
        ).fetchall()

    if not participants:
        print("\nAucun participant ou score disponible pour ce questionnaire.")
        return

    titre_questionnaire = ids_disponibles[id_q_choisi]
    print("\n==================================================")
    print(f" STATISTIQUES POUR : {titre_questionnaire}")
    print("==================================================")

    scores = [float(p[2]) for p in participants]
    stats_globales = _calculer_agregats(scores)

    print("\n--- 1. Statistiques Globales ---")
    print(f"  • Nombre de réponses : {stats_globales['Nombre']}")
    print(f"  • Score moyen        : {stats_globales['Moyenne']:.2f}")
    print(f"  • Médiane            : {stats_globales['Médiane']:.2f}")
    print(f"  • Écart-type         : {stats_globales['Écart_type']:.2f}")
    print(f"  • Minimum            : {stats_globales['Min']:.2f}")
    print(f"  • Maximum            : {stats_globales['Max']:.2f}")

    # 2. Ventilation par Genre
    print("\n--- 2. Ventilation par Genre ---")
    par_genre = defaultdict(list)
    for _, genre, score in participants:
        if genre is not None and str(genre).strip():
            par_genre[str(genre)].append(float(score))

    if par_genre:
        lignes_genre = []
        for genre in sorted(par_genre):
            st = _calculer_agregats(par_genre[genre])
            lignes_genre.append([
                genre,
                str(st["Nombre"]),
                _fmt_num(st["Moyenne"]),
                _fmt_num(st["Médiane"]),
                _fmt_num(st["Min"]),
                _fmt_num(st["Max"]),
                _fmt_num(st["Écart_type"]),
            ])
        print(_formater_tableau(["genre", "Nombre", "Moyenne", "Médiane", "Min", "Max", "Écart_type"], lignes_genre))
    else:
        print("  (Aucune donnée de genre disponible ou renseignée)")

    # 3. Ventilation par Tranche d'âge
    print("\n--- 3. Ventilation par Tranche d'âge ---")
    par_age = defaultdict(list)
    a_des_ages = False
    for age, _, score in participants:
        if age is not None:
            a_des_ages = True
            tranche = _tranche_age(int(age))
            if tranche is not None:
                par_age[tranche].append(float(score))

    if a_des_ages:
        lignes_age = []
        for label, _, _ in TRANCHES_AGE:
            st = _calculer_agregats(par_age[label])
            lignes_age.append([
                label,
                str(st["Nombre"]),
                _fmt_num(st["Moyenne"]),
                _fmt_num(st["Médiane"]),
                _fmt_num(st["Min"]),
                _fmt_num(st["Max"]),
                _fmt_num(st["Écart_type"]),
            ])
        print(_formater_tableau(["tranche_age", "Nombre", "Moyenne", "Médiane", "Min", "Max", "Écart_type"], lignes_age))
    else:
        print("  (Aucune donnée d'âge disponible ou renseignée)")

    print("\n==================================================\n")


if __name__ == "__main__":
    id_arg = int(sys.argv[1]) if len(sys.argv) >= 2 else None
    db_arg = sys.argv[2] if len(sys.argv) >= 3 else "data/plateforme.db"
    afficher_statistiques(db_path=db_arg, id_questionnaire=id_arg)

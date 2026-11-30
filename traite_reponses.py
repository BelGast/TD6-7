import csv
import sys
from src.ingestion import charger_questionnaire, charger_reponses
from src.fct_domaine import anonymiser, score_response, valider_reponse

def sauvegarde_reponses(reponses_valides: list, scores: list, output_file: str) -> None:
    """
    Sauvegarde une liste de réponses anonymisées et leurs scores associés 
    dans un fichier CSV, en conservant la structure d'origine et en plaçant 
    l'identifiant anonyme en première colonne.

    Entrées :
        reponses_valides : liste de dictionnaires représentant les réponses 
            anonymisées (contenant les sections 'general' et 'reponses').
        scores : liste de nombres flottants représentant les scores calculés 
            pour chaque réponse (dans le même ordre que reponses_valides).
        output_file : chaîne de caractères représentant le chemin ou le nom 
            du fichier CSV de sortie à créer.

    Sorties :
        Aucune (crée un fichier CSV sur le disque).

    Choix de conception & Contraintes :
        - La structure d'origine est reconstituée en fusionnant les sections 
          'general' et 'reponses'.
        - **Contrainte de format** : La colonne 'id_anonyme' est systématiquement 
          forcée en première position (colonne 0) du fichier CSV.
        - Le score calculé est ajouté à la fin sous la colonne 'score_total'.
        - L'encodage utilisé est 'utf-8'.

    Conditions d'application :
        - `reponses_valides` et `scores` doivent être de la même longueur.
        - Chaque dictionnaire de réponse doit contenir un champ 'id_anonyme' 
          dans sa section 'general'.
    """
    if len(reponses_valides) != len(scores):
        raise ValueError("Le nombre de réponses et le nombre de scores doivent être identiques.")

    lignes_a_sauvegarder = []

    for rep, score in zip(reponses_valides, scores):
        ligne = {}
        
        # 1. On s'assure de placer 'id_anonyme' en premier s'il existe
        if "general" in rep and "id_anonyme" in rep["general"]:
            ligne["id_anonyme"] = rep["general"]["id_anonyme"]
            
        # 2. On ajoute le reste des éléments de 'general' (sauf id_anonyme déjà traité)
        if "general" in rep:
            for k, v in rep["general"].items():
                if k != "id_anonyme":
                    ligne[k] = v
                    
        # 3. On ajoute les réponses au questionnaire
        if "reponses" in rep:
            ligne.update(rep["reponses"])
            
        # 4. On ajoute le score total à la fin
        ligne["score_total"] = score
        
        lignes_a_sauvegarder.append(ligne)

    # Collecte de toutes les colonnes présentes dans l'ordre d'apparition
    colonnes = []
    for ligne in lignes_a_sauvegarder:
        for cle in ligne:
            if cle not in colonnes:
                colonnes.append(cle)

    # Force 'id_anonyme' en première colonne et 'score_total' en dernière colonne
    if "id_anonyme" in colonnes:
        colonnes.remove("id_anonyme")
        colonnes.insert(0, "id_anonyme")
    if "score_total" in colonnes:
        colonnes.remove("score_total")
        colonnes.append("score_total")

    with open(output_file, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=colonnes)
        writer.writeheader()
        writer.writerows(lignes_a_sauvegarder)


if __name__ == "__main__":
    # Vérification des arguments CLI (fichier réponses, fichier questions, sortie optionnelle)
    if len(sys.argv) not in (3, 4):
        print(
            "Usage: python traite_reponses.py <chemin_vers_reponses.csv/xlsx> "
            "<chemin_vers_questions.json> [fichier_sortie.csv]"
        )
        sys.exit(1)

    fichier_reponses = sys.argv[1]
    fichier_questions = sys.argv[2]
    fichier_sortie = sys.argv[3] if len(sys.argv) == 4 else "reponses_anonymisees_scorees.csv"

    # Chargement des définitions et des réponses brutes
    questions = charger_questionnaire(fichier_questions)
    reponses = charger_reponses(fichier_reponses)

    # Anonymisation, validation puis calcul du score pour chaque participant
    reponses_valides = []
    scores = []
    for idx, reponse in enumerate(reponses):
        reponse_anonymisee = anonymiser(reponse)
        if not valider_reponse(reponse_anonymisee, questions["questions"]):
            print(f"Réponse {idx + 1} : Réponse invalide après anonymisation.")
            continue
        reponses_valides.append(reponse_anonymisee)
        score = score_response(reponse_anonymisee, questions["questions"])
        scores.append(score)

    # Sauvegarde finale du CSV anonymisé et scoré
    sauvegarde_reponses(reponses_valides, scores, fichier_sortie)
    print(f"Export terminé : {len(reponses_valides)} réponse(s) sauvegardée(s) dans '{fichier_sortie}'.")

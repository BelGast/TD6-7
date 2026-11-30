"""
Ce module contient les fonctions élémentaires pour le traitement des réponses aux 
questionnaires de l'outil OpenStudy.

Un questionnaire est représenté par un dictionnaire Python, où chaque clé correspond à
une question. Pour chaque question, le type de valeur (numérique ou choix multiple), 
l'intervalle de valeurs acceptables, et les réponses possibles sont définis. Pour les
réponses à choix multiples, les scores (pondérations) associés à chaque réponse sont 
également spécifiés. Pour les questions numériques, l'intervalle de valeurs acceptables 
est défini par un tuple (min, max) et une indication d'un score inversé (True ou False) 
peut être fourni. Dans ce cas, le score est calculé en inversant la valeur de la réponse 
par rapport à l'intervalle (min = 1.0, max : 0.0).

Chaque question peut également inclure une pondération qui indique l'importance relative 
de la question dans le calcul du score total.

Les scores pour chaque question sont calculés en fonction des réponses fournies, et r
ramené à une échelle de 0 à 1. Le score total du questionnaire est ensuite calculé en
faisant la moyenne pondérée des scores de chaque question, en tenant compte des
pondérations spécifiées.
"""

import copy
import random
import re
from typing import Callable, Optional

CHAMPS_IDENTIFIANTS = ("nom", "prenom", "email")


def anonymiser(
    reponse: dict,
    generer_id: Optional[Callable[[], str]] = None,
) -> dict:
    """
    Anonymise une réponse à un questionnaire.

    Les champs directement identifiants de la section "general" (nom, prénom,
    email) sont retirés et remplacés par un identifiant unique généré
    aléatoirement de la forme "P0000" (un P suivi de quatre chiffres
    aléatoires), stocké dans le champ "id_anonyme". Les valeurs de ces champs
    sont également masquées (remplacées par "XXX") si elles apparaissent en
    tant que mot entier dans le champ "commentaire" (recherche insensible à
    la casse).

    Entrées :
        reponse : dictionnaire représentant la réponse au questionnaire.
            Doit contenir une clé "general" pouvant inclure les clés
            "nom", "prenom", "email" et "commentaire".
        generer_id : fonction optionnelle sans argument retournant une
            chaîne, utilisée pour générer l'identifiant anonyme. Par défaut,
            génère un identifiant "P" + 4 chiffres aléatoires (ex: "P0427").

    Sorties :
        Un nouveau dictionnaire (la réponse d'origine n'est pas modifiée),
        avec les champs identifiants supprimés de "general", un champ
        "id_anonyme" ajouté, et le "commentaire" nettoyé des valeurs
        identifiantes qui y apparaissaient.
    """
    if generer_id is None:
        generer_id = lambda: f"P{random.randint(0, 9999):04d}"

    reponse_anonymisee = copy.deepcopy(reponse)
    general = reponse_anonymisee.setdefault("general", {})

    valeurs_a_masquer = []
    for champ in CHAMPS_IDENTIFIANTS:
        valeur = general.pop(champ, None)
        if valeur is not None and str(valeur).strip():
            valeurs_a_masquer.append(str(valeur))

    general["id_anonyme"] = generer_id()

    commentaire = general.get("commentaire")
    if commentaire:
        for valeur in sorted(valeurs_a_masquer, key=len, reverse=True):
            pattern = r"\b" + re.escape(valeur) + r"\b"
            commentaire = re.sub(pattern, "XXX", commentaire, flags=re.IGNORECASE)
        general["commentaire"] = commentaire

    return reponse_anonymisee

def valider_champs_obligatoires(reponses: dict, questions: dict) -> bool:
    """
    Vérifie que tous les champs obligatoires sont présents dans une réponse.

    Entrées :
        reponses : dictionnaire de réponses au questionnaire (anonymisée),
            avec une section "general" (devant contenir "id_anonyme") et
            une section "reponses" (devant contenir une entrée pour chaque
            question définie dans `questions`).
        questions : dictionnaire de définition du questionnaire, une entrée
            par question (clé = identifiant de la question).

    Sorties :
        True si tous les champs obligatoires sont présents, False sinon.

    Conditions d'application :
        `reponses` et `questions` ne doivent pas être None.
    """
    assert reponses is not None
    assert questions is not None

    general = reponses.get("general")
    if general is None:
        return False
    if "id_anonyme" not in general:
        return False

    reponses_champ = reponses.get("reponses")
    if reponses_champ is None:
        return False
    for question_id in questions:
        if question_id not in reponses_champ:
            return False

    return True

def valider_valeurs(reponses: dict, questions: dict) -> bool:
    """
    Vérifie que les valeurs des réponses correspondent à la définition du
    questionnaire.

    Entrées :
        reponses : dictionnaire de réponses au questionnaire, avec une
            section "reponses" contenant, pour certaines ou toutes les
            questions, la valeur donnée par le répondant.
        questions : dictionnaire de définition du questionnaire, une entrée
            par question (clé = identifiant de la question), avec pour
            chaque question un "type" ("numerique" ou "choix_multiple") et,
            selon le type, un "intervalle" (tuple min, max) ou des
            "réponses_possibles" (dictionnaire valeur -> pondération).

    Sorties :
        True si, pour chaque question répondue, la valeur est du bon type
        (numérique pour "numerique", chaîne de caractères pour
        "choix_multiple") et est une valeur possible d'après la définition
        du questionnaire (comprise dans l'intervalle pour "numerique",
        présente dans les réponses possibles pour "choix_multiple").
        False sinon. Les questions non répondues sont ignorées par cette
        fonction (leur présence est vérifiée par `valider_champs_oblogatoires`).

    Conditions d'application :
        `reponses` et `questions` ne doivent pas être None.
    """
    assert reponses is not None
    assert questions is not None

    reponses_champ = reponses.get("reponses", {})

    for question_id, definition in questions.items():
        if question_id not in reponses_champ:
            continue

        valeur = reponses_champ[question_id]
        type_question = definition.get("type")

        if type_question == "numerique":
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
                return False
            minimum, maximum = definition.get("intervalle", (None, None))
            if minimum is None or maximum is None:
                return False
            if not (minimum <= valeur <= maximum):
                return False

        elif type_question == "choix_multiple":
            if not isinstance(valeur, str):
                return False
            reponses_possibles = definition.get("réponses_possibles", {})
            if valeur not in reponses_possibles:
                return False

        else:
            return False

    return True

def valider_reponse(reponses: dict, questions: dict) -> bool:
    """
    Vérifie qu'une réponse à un questionnaire est valide.

    Entrées :
        reponses : dictionnaire de réponses au questionnaire (voir
            `valider_champs_obligatoires` et `valider_valeurs`).
        questions : dictionnaire de définition du questionnaire (voir
            `valider_champs_obligatoires` et `valider_valeurs`).

    Sorties :
        True si tous les champs obligatoires sont présents (voir
        `valider_champs_obligatoires`) et si toutes les valeurs sont valides
        (voir `valider_valeurs`). False sinon.

    Conditions d'application :
        `reponses` et `questions` ne doivent pas être None.
    """
    assert reponses is not None
    assert questions is not None

    return valider_champs_obligatoires(reponses, questions) and valider_valeurs(reponses, questions)

def score_response(reponses : dict, questions : dict) -> float:
    """
    Calcule le score total d'une réponse à un questionnaire.

    Entrées :
        reponses : dictionnaire de réponses au questionnaire (voir
            `valider_reponse`).
        questions : dictionnaire de définition du questionnaire (voir
            `valider_reponse`).

    Condition d'application : 
        `reponses` et `questions` ne doivent pas être None et doivent être valides 
        (voir `valider_reponse`).

    Sorties :
        Le score total de la réponse. Celui ci est calculé par une moyenne pondérée du 
        score de chaque réponse. Le score de chaque réponse est calculé comme une valeur 
        entre 0 et 1, en fonction soit des bornes de l'intervalle pour les questions 
        numériques, soit des pondérations des réponses possibles pour les questions à
        choix multiples. Si une question est marquée comme "inversée", le score est
        calculé en inversant la valeur du score de la réponse (1 - score). 
    """
    assert reponses is not None
    assert questions is not None

    sum_score = 0.0
    sum_weight = 0.0
    for question_id, definition in questions.items():
        valeur = reponses["reponses"][question_id]
        type_question = definition.get("type")
        weight = definition.get("pondération", 1.0)
        inverse = definition.get("inversé", False)
        score = 0.0
        if type_question == "numerique":
            minimum, maximum = definition.get("intervalle", (None, None))
            if minimum == maximum: score = 1.0
            elif minimum is not None and maximum is not None:
                score = (valeur - minimum) / (maximum - minimum)
        elif type_question == "choix_multiple":
            reponses_possibles = definition.get("réponses_possibles", {})
            raw_score = reponses_possibles.get(valeur, 0.0)
            if reponses_possibles:
                min_s = min(reponses_possibles.values())
                max_s = max(reponses_possibles.values())
                # Normalise sur [0, 1] si l'échelle du questionnaire dépasse [0, 1] (ex: 0..5 dans sommeil.json)
                if min_s < 0.0 or max_s > 1.0:
                    score = 1.0 if min_s == max_s else (raw_score - min_s) / (max_s - min_s)
                else:
                    score = raw_score
            else:
                score = 0.0
        if inverse:
            score = 1.0 - score
        sum_score += score * weight
        sum_weight += weight

    if sum_weight == 0.0:
        return 0.0
    return sum_score / sum_weight

if __name__ == "__main__":
    # Exemple d'utilisation des fonctions du module
    reponse_exemple = {
        "general": {
            "nom": "Dupont",
            "prenom": "Jean",
            "age": 30,
            "sexe": "M",
            "email": "jean.dupont@example.com",
            "commentaire": "Ceci est un de Jean commentaire avec des informations identifiantes."
        },
        "reponses": {
            "q1": 3,
            "q2": "B",
            "q3": 5,
            "q4": "A",
            "q5": 2
        }
    }
    questions_exemple = {
        "q1": {"type": "numerique", "intervalle": (1, 5), "pondération": 2.0},
        "q2": {"type": "choix_multiple", "réponses_possibles": {"A": 0.0, "B": 1.0, "C": 0.5}, "pondération": 1.0},
        "q3": {"type": "numerique", "intervalle": (1, 5), "pondération": 2.0, "inversé": True},
        "q4": {"type": "choix_multiple", "réponses_possibles": {"A": 1.0, "B": 0.0, "C": 0.5}, "pondération": 1.0, "inversé": True},
        "q5": {"type": "numerique", "intervalle": (1, 3), "pondération": 3.0}
    }
    reponse_anonymisee = anonymiser(reponse_exemple)
    print("Réponse anonymisée :")
    print(reponse_anonymisee)
    val = valider_reponse(reponse_anonymisee, questions_exemple)
    print(f"Validation de la réponse : {val}")
    score = score_response(reponse_anonymisee, questions_exemple)
    print(f"Score total de la réponse : {score}")
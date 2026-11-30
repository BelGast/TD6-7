from contextlib import closing
import csv
import os
import sqlite3
import tempfile
import unittest

from charger_vers_db import charger_dans_base_de_donnees
from init_db import initialiser_base_de_donnees
from src.fct_domaine import anonymiser, score_response, valider_reponse
from src.ingestion import charger_questionnaire, charger_reponses
from src.pdf_questionnaire import (
    charger_questionnaire_depuis_db,
    generer_pdf_depuis_db,
    generer_pdf_depuis_json,
    generer_pdf_questionnaire,
)
from statistiques_questionnaire import afficher_statistiques
from traite_reponses import sauvegarde_reponses


class TestDomaine(unittest.TestCase):
    def setUp(self):
        self.questions = {
            "q_num": {"type": "numerique", "intervalle": [0, 10], "pondération": 2.0},
            "q_qcm": {
                "type": "choix_multiple",
                "réponses_possibles": {"Jamais": 0.0, "Parfois": 2.0, "Toujours": 4.0},
                "pondération": 1.0,
            },
            "q_inv": {
                "type": "numerique",
                "intervalle": [0, 10],
                "pondération": 1.0,
                "inversé": True,
            },
        }

    def test_anonymiser_masque_commentaire_et_conserve_original(self):
        brute = {
            "general": {
                "nom": "Dupont",
                "prenom": "Jean",
                "age": 30,
                "sexe": "M",
                "email": "jean@example.com",
                "commentaire": "Jean Dupont (jean@example.com) signale un bon sommeil.",
            },
            "reponses": {"q_num": 5, "q_qcm": "Parfois", "q_inv": 2},
        }
        anon = anonymiser(brute, generer_id=lambda: "P0042")
        self.assertIn("nom", brute["general"])
        self.assertEqual(anon["general"]["id_anonyme"], "P0042")
        self.assertNotIn("nom", anon["general"])
        self.assertNotIn("prenom", anon["general"])
        self.assertNotIn("email", anon["general"])
        self.assertEqual(anon["general"]["commentaire"], "XXX XXX (XXX) signale un bon sommeil.")
        self.assertTrue(valider_reponse(anon, self.questions))

    def test_valider_reponse_erreurs(self):
        anon = anonymiser(
            {"general": {"nom": "A"}, "reponses": {"q_num": 12, "q_qcm": "Parfois", "q_inv": 2}},
            generer_id=lambda: "P0001",
        )
        self.assertFalse(valider_reponse(anon, self.questions))

        anon["reponses"]["q_num"] = 5
        anon["reponses"]["q_qcm"] = "Inconnu"
        self.assertFalse(valider_reponse(anon, self.questions))

    def test_score_response_normalise(self):
        anon = anonymiser(
            {"general": {"nom": "A"}, "reponses": {"q_num": 10, "q_qcm": "Toujours", "q_inv": 0}},
            generer_id=lambda: "P0001",
        )
        self.assertAlmostEqual(score_response(anon, self.questions), 1.0)


class TestIngestionEtPipeline(unittest.TestCase):
    def test_sommeil_json_et_csv_exemple(self):
        q = charger_questionnaire("data/sommeil.json")
        reponses = charger_reponses("data/reponses_sommeil_exemple.csv")
        self.assertEqual(len(reponses), 4)

        valides = []
        scores = []
        for rep in reponses:
            anon = anonymiser(rep)
            self.assertTrue(valider_reponse(anon, q["questions"]))
            score = score_response(anon, q["questions"])
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)
            valides.append(anon)
            scores.append(score)

        with tempfile.TemporaryDirectory() as tmpdir:
            sortie = os.path.join(tmpdir, "out.csv")
            sauvegarde_reponses(valides, scores, sortie)
            with open(sortie, "r", encoding="utf-8") as f:
                lecteur = csv.reader(f)
                entete = next(lecteur)
            self.assertEqual(entete[0], "id_anonyme")
            self.assertEqual(entete[-1], "score_total")

    def test_workflow_sqlite_complet(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            self.assertTrue(initialiser_base_de_donnees(db_path=db_path, schema_path="conception/schema.sql"))

            nb = charger_dans_base_de_donnees(
                "data/reponses_sommeil_exemple.csv",
                "data/sommeil.json",
                db_path=db_path,
            )
            self.assertEqual(nb, 4)

            with closing(sqlite3.connect(db_path)) as conn:
                nb_part = conn.execute("SELECT COUNT(*) FROM participant").fetchone()[0]
                nb_rep = conn.execute("SELECT COUNT(*) FROM repond").fetchone()[0]
                self.assertEqual(nb_part, 4)
                self.assertEqual(nb_rep, 4 * 7)

            # Vérifie que le module de statistiques s'exécute sans erreur
            afficher_statistiques(db_path=db_path, id_questionnaire=1)


class TestGenerationPDF(unittest.TestCase):
    def test_pdf_depuis_json_et_depuis_db(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_json = os.path.join(tmpdir, "sommeil.pdf")
            generer_pdf_depuis_json("data/sommeil.json", pdf_json)
            self.assertTrue(os.path.exists(pdf_json))

            with open(pdf_json, "rb") as f:
                contenu_json = f.read()
            self.assertTrue(contenu_json.startswith(b"%PDF-1.4"))
            self.assertIn(b"%%EOF", contenu_json)
            self.assertIn(b"xref", contenu_json)
            self.assertIn(b"Sommeil et bien-etre", contenu_json.replace(b"\xea", b"e"))
            self.assertIn(b"Ces deux derni", contenu_json)

            db_path = os.path.join(tmpdir, "test_pdf.db")
            initialiser_base_de_donnees(db_path=db_path, schema_path="conception/schema.sql")
            charger_dans_base_de_donnees(
                "data/reponses_sommeil_exemple.csv",
                "data/sommeil.json",
                db_path=db_path,
            )

            q_db = charger_questionnaire_depuis_db(1, db_path=db_path)
            self.assertEqual(len(q_db["questions"]), 7)

            pdf_db = os.path.join(tmpdir, "sommeil_db.pdf")
            generer_pdf_depuis_db(1, pdf_db, db_path=db_path)
            with open(pdf_db, "rb") as f:
                contenu_db = f.read()
            self.assertTrue(contenu_db.startswith(b"%PDF-1.4"))
            self.assertIn(b"%%EOF", contenu_db)
            self.assertIn(b"Tous les jours", contenu_db)

    def test_pdf_multipages_et_erreurs(self):
        questions = {
            f"q{i}": {
                "libellé": f"Question numéro {i} avec un intitulé suffisamment long pour tester le retour à la ligne.",
                "type": "choix_multiple",
                "réponses_possibles": {"Option A": 0.0, "Option B": 0.5, "Option C": 1.0},
                "pondération": 1.0,
            }
            for i in range(1, 21)
        }
        q_long = {"titre": "Grand questionnaire de test", "version": "2.0", "questions": questions}
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_long = os.path.join(tmpdir, "long.pdf")
            generer_pdf_questionnaire(q_long, pdf_long)
            with open(pdf_long, "rb") as f:
                data = f.read()
            self.assertGreaterEqual(data.count(b"/Type /Page "), 2)

            with self.assertRaises(FileNotFoundError):
                charger_questionnaire_depuis_db(1, db_path=os.path.join(tmpdir, "inexistante.db"))

            db_vide = os.path.join(tmpdir, "vide.db")
            initialiser_base_de_donnees(db_path=db_vide, schema_path="conception/schema.sql")
            with self.assertRaises(ValueError):
                charger_questionnaire_depuis_db(999, db_path=db_vide)


if __name__ == "__main__":
    unittest.main()

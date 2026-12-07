# Tests de l'encodage et de la correction des scores (F-04) : Passage.encoder_score,
# Passage.corriger_score et GrandJeu.passages_a_noter.
# Chaque test reprend une ligne des tableaux de la page wiki « Spécifications ».

import unittest
from datetime import datetime

from domaine import ErreurJeu, GrandJeu

MESSAGE_PLAGE = "le score doit être un nombre entier de 0 à 10."


def h(texte):
    return datetime.strptime(texte, "%H:%M")


def jeu_test():
    # Le jeu d'exemple : 7 équipes, 6 postes, de 14h00 à 17h30, rotation calculée
    jeu = GrandJeu("Test", h("14:00"), h("17:30"))
    for nom in ["Loups", "Aigles", "Castors", "Renards", "Faucons", "Ours", "Lynx"]:
        jeu.ajouter_equipe(nom)
    for nom in ["Corde", "Boussole", "Énigme", "Course", "Nœuds", "Trésor"]:
        jeu.ajouter_poste(nom)
    jeu.calculer_rotation()
    return jeu


class TestEncoderScore(unittest.TestCase):
    def setUp(self):
        jeu = jeu_test()
        self.passage = jeu.passages_de(jeu.equipes[2])[0]  # Castors à Énigme, 14h00-14h20

    def verifier(self, avant, valeur, apres):
        self.passage.score = avant
        self.passage.encoder_score(valeur)
        self.assertEqual(self.passage.score, apres)

    def verifier_erreur(self, avant, valeur, message):
        self.passage.score = avant
        with self.assertRaises(ErreurJeu) as contexte:
            self.passage.encoder_score(valeur)
        self.assertEqual(str(contexte.exception), message)
        self.assertEqual(self.passage.score, avant)  # score inchangé

    def test_score_valide(self):  # cas 1
        self.verifier(None, 7, 7)

    def test_borne_basse(self):  # cas 2
        self.verifier(None, 0, 0)

    def test_borne_haute(self):  # cas 3
        self.verifier(None, 10, 10)

    def test_negatif(self):  # cas 4
        self.verifier_erreur(None, -1, MESSAGE_PLAGE)

    def test_trop_grand(self):  # cas 5
        self.verifier_erreur(None, 11, MESSAGE_PLAGE)

    def test_nombre_a_virgule(self):  # cas 6
        self.verifier_erreur(None, 7.5, MESSAGE_PLAGE)

    def test_texte(self):  # cas 7
        self.verifier_erreur(None, "7", MESSAGE_PLAGE)

    def test_booleen(self):  # cas 8
        self.verifier_erreur(None, True, MESSAGE_PLAGE)

    def test_deja_un_score(self):  # cas 9
        self.verifier_erreur(7, 8, "cette épreuve a déjà un score (7). Corrige-le si besoin.")

    def test_plage_controlee_en_premier(self):  # cas 10
        self.verifier_erreur(7, 11, MESSAGE_PLAGE)


class TestCorrigerScore(unittest.TestCase):
    def setUp(self):
        jeu = jeu_test()
        self.passage = jeu.passages_de(jeu.equipes[2])[0]  # même passage

    def verifier(self, avant, valeur, apres):
        self.passage.score = avant
        self.passage.corriger_score(valeur)
        self.assertEqual(self.passage.score, apres)

    def verifier_erreur(self, avant, valeur, message):
        self.passage.score = avant
        with self.assertRaises(ErreurJeu) as contexte:
            self.passage.corriger_score(valeur)
        self.assertEqual(str(contexte.exception), message)
        self.assertEqual(self.passage.score, avant)  # score inchangé

    def test_correction(self):  # cas 1 (EF-04.5)
        self.verifier(3, 8, 8)

    def test_correction_vers_zero(self):  # cas 2
        self.verifier(3, 0, 0)

    def test_meme_valeur(self):  # cas 3
        self.verifier(3, 3, 3)

    def test_trop_grand(self):  # cas 4
        self.verifier_erreur(3, 11, MESSAGE_PLAGE)

    def test_negatif(self):  # cas 5
        self.verifier_erreur(3, -1, MESSAGE_PLAGE)

    def test_pas_encore_de_score(self):  # cas 6
        self.verifier_erreur(None, 5, "cette épreuve n'a pas encore de score à corriger.")

    def test_plage_controlee_en_premier(self):  # cas 7
        self.verifier_erreur(None, 11, MESSAGE_PLAGE)


class TestPassagesANoter(unittest.TestCase):
    def setUp(self):
        self.jeu = jeu_test()

    def test_jeu_pas_commence(self):  # cas 1
        self.assertEqual(self.jeu.passages_a_noter(h("13:59")), [])

    def test_premier_creneau(self):  # cas 2
        a_noter = self.jeu.passages_a_noter(h("14:00"))
        self.assertEqual(len(a_noter), 6)
        self.assertEqual([p.equipe.nom for p in a_noter],
                         ["Loups", "Aigles", "Castors", "Renards", "Faucons", "Ours"])  # pas Lynx
        self.assertEqual((a_noter[0].equipe.nom, a_noter[0].poste.nom), ("Loups", "Corde"))

    def test_deux_creneaux_commences(self):  # cas 3
        self.assertEqual(len(self.jeu.passages_a_noter(h("14:25"))), 12)

    def test_score_encode_retire(self):  # cas 4
        loups = self.jeu.equipes[0]
        self.jeu.encoder_score(loups, self.jeu.creneaux[0], 7, h("14:05"))  # Loups à Corde
        a_noter = self.jeu.passages_a_noter(h("14:25"))
        self.assertEqual(len(a_noter), 11)
        self.assertNotIn(self.jeu.passages_de(loups)[0], a_noter)

    def test_jeu_termine(self):  # cas 5
        self.assertEqual(len(self.jeu.passages_a_noter(h("16:30"))), 42)

    def test_rotation_pas_calculee(self):  # cas 6
        jeu = GrandJeu("Sans rotation", h("14:00"), h("17:30"))
        jeu.ajouter_equipe("Loups")
        jeu.ajouter_poste("Corde")
        self.assertEqual(jeu.passages_a_noter(h("15:00")), [])


if __name__ == "__main__":
    unittest.main()
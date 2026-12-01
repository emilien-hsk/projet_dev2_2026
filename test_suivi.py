# Tests du suivi du jeu en direct (F-03).
# Lancement : python -m unittest test_suivi

import unittest
from datetime import datetime

from domaine import GrandJeu, EtatPassage


def h(texte):
    return datetime.strptime(texte, "%H:%M")


def jeu_test():
    jeu = GrandJeu("Test", h("14:00"), h("17:30"))
    for nom in ["Loups", "Aigles", "Castors", "Renards", "Faucons", "Ours", "Lynx"]:
        jeu.ajouter_equipe(nom)
    for nom in ["Corde", "Boussole", "Énigme", "Course", "Nœuds", "Trésor"]:
        jeu.ajouter_poste(nom)
    jeu.calculer_rotation()
    return jeu


class TestEtat(unittest.TestCase):
    def test_etats_autour_du_premier_creneau(self):
        jeu = jeu_test()
        passage = jeu.passages_de(jeu.equipes[0])[0]  # Loups, 14h00-14h20
        self.assertEqual(passage.etat(h("13:59")), EtatPassage.A_VENIR)
        self.assertEqual(passage.etat(h("14:00")), EtatPassage.EN_COURS)
        self.assertEqual(passage.etat(h("14:19")), EtatPassage.EN_COURS)
        self.assertEqual(passage.etat(h("14:20")), EtatPassage.JOUE)  # fin exclue


class TestPassageActuel(unittest.TestCase):
    def test_pendant_un_creneau(self):
        jeu = jeu_test()
        passage = jeu.passage_actuel(jeu.equipes[0], h("14:25"))
        self.assertEqual(passage.poste.nom, "Boussole")

    def test_avant_le_debut(self):
        jeu = jeu_test()
        self.assertIsNone(jeu.passage_actuel(jeu.equipes[0], h("13:00")))

    def test_apres_le_dernier_creneau(self):
        jeu = jeu_test()
        self.assertIsNone(jeu.passage_actuel(jeu.equipes[0], h("16:20")))

    def test_sans_rotation(self):
        jeu = GrandJeu("Vide", h("14:00"), h("17:30"))
        jeu.ajouter_equipe("Loups")
        self.assertIsNone(jeu.passage_actuel(jeu.equipes[0], h("14:25")))


class TestPassageSuivant(unittest.TestCase):
    def test_pendant_un_creneau(self):
        jeu = jeu_test()
        passage = jeu.passage_suivant(jeu.equipes[0], h("14:25"))
        self.assertEqual(passage.poste.nom, "Énigme")
        self.assertEqual(passage.creneau.debut, h("14:40"))

    def test_avant_le_debut(self):
        jeu = jeu_test()
        passage = jeu.passage_suivant(jeu.equipes[0], h("13:00"))
        self.assertEqual(passage.poste.nom, "Corde")

    def test_au_debut_exact_d_un_creneau(self):
        jeu = jeu_test()
        passage = jeu.passage_suivant(jeu.equipes[0], h("14:00"))
        self.assertEqual(passage.poste.nom, "Boussole")  # strictement après

    def test_pendant_le_dernier_creneau(self):
        jeu = jeu_test()
        self.assertIsNone(jeu.passage_suivant(jeu.equipes[0], h("16:10")))

    def test_sans_rotation(self):
        jeu = GrandJeu("Vide", h("14:00"), h("17:30"))
        jeu.ajouter_equipe("Loups")
        self.assertIsNone(jeu.passage_suivant(jeu.equipes[0], h("14:25")))


if __name__ == "__main__":
    unittest.main()
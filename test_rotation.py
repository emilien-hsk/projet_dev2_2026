# Tests de la rotation (F-02) : calculer_rotation, equipe_au_poste et lignes_par_poste.
# Chaque test reprend une ligne du tableau de la page wiki « Spécifications ».
# Lancement : python -m unittest test_rotation

import unittest
from datetime import datetime

from domaine import GrandJeu, ErreurJeu, Poste, Creneau
from tui import lignes_par_poste


def h(texte):
    return datetime.strptime(texte, "%H:%M")


def creer_jeu(nb_equipes, nb_postes, fin="17:30"):
    """Crée un jeu de 14h00 à fin, avec des équipes E1, E2... et des postes P1, P2..."""
    jeu = GrandJeu("Test", h("14:00"), h(fin))
    for i in range(1, nb_equipes + 1):
        jeu.ajouter_equipe("E" + str(i))
    for i in range(1, nb_postes + 1):
        jeu.ajouter_poste("P" + str(i))
    return jeu


def jeu_exemple():
    """Le jeu d'exemple : 7 équipes, 6 postes, de 14h00 à 17h30, rotation calculée."""
    jeu = GrandJeu("Test", h("14:00"), h("17:30"))
    for nom in ["Loups", "Aigles", "Castors", "Renards", "Faucons", "Ours", "Lynx"]:
        jeu.ajouter_equipe(nom)
    for nom in ["Corde", "Boussole", "Énigme", "Course", "Nœuds", "Trésor"]:
        jeu.ajouter_poste(nom)
    jeu.calculer_rotation()
    return jeu


class TestCalculerRotation(unittest.TestCase):
    def test_jeu_exemple(self):  # cas 1
        jeu = jeu_exemple()
        self.assertEqual(len(jeu.positions), 7)
        self.assertEqual(jeu.positions[6].nom, "Attente (QG)")
        self.assertEqual(len(jeu.creneaux), 7)
        self.assertEqual(len(jeu.passages), 49)

    def test_6_equipes_6_postes(self):  # cas 2
        jeu = creer_jeu(6, 6, fin="16:00")
        jeu.calculer_rotation()
        self.assertEqual(len(jeu.creneaux), 6)
        self.assertEqual(len(jeu.passages), 36)

    def test_10_equipes_10_postes(self):  # cas 3
        jeu = creer_jeu(10, 10)
        jeu.calculer_rotation()
        self.assertEqual(len(jeu.creneaux), 10)
        self.assertEqual(str(jeu.creneaux[9]), "17h00-17h20")

    def test_2_equipes_4_postes(self):  # cas 4
        jeu = creer_jeu(2, 4, fin="17:00")
        jeu.calculer_rotation()
        self.assertEqual(len(jeu.creneaux), 4)
        self.assertEqual(len(jeu.passages), 8)

    def test_jeu_court(self):  # cas 5
        jeu = creer_jeu(7, 6, fin="15:00")
        jeu.calculer_rotation()
        self.assertEqual(len(jeu.creneaux), 3)
        self.assertEqual(len(jeu.passages), 21)

    def test_aucune_equipe(self):  # cas 6
        jeu = creer_jeu(0, 3)
        with self.assertRaises(ErreurJeu):
            jeu.calculer_rotation()

    def test_aucun_poste(self):  # cas 7
        jeu = creer_jeu(3, 0)
        with self.assertRaises(ErreurJeu):
            jeu.calculer_rotation()

    def test_trop_d_equipes(self):  # cas 8
        jeu = creer_jeu(8, 6)
        with self.assertRaises(ErreurJeu):
            jeu.calculer_rotation()

    def test_jeu_trop_court(self):  # cas 9
        jeu = creer_jeu(2, 2, fin="14:10")
        with self.assertRaises(ErreurJeu):
            jeu.calculer_rotation()

    def test_calcul_deux_fois(self):  # cas 10
        jeu = jeu_exemple()
        jeu.calculer_rotation()
        self.assertEqual(len(jeu.passages), 49)

    def test_calcul_refuse(self):  # cas 11
        jeu = creer_jeu(8, 6)
        with self.assertRaises(ErreurJeu):
            jeu.calculer_rotation()
        self.assertEqual(jeu.passages, [])


class TestEquipeAuPoste(unittest.TestCase):
    def test_corde_14h00(self):  # cas 1
        jeu = jeu_exemple()
        equipe = jeu.equipe_au_poste(jeu.positions[0], jeu.creneaux[0])
        self.assertEqual(equipe.nom, "Loups")

    def test_corde_14h20(self):  # cas 2
        jeu = jeu_exemple()
        equipe = jeu.equipe_au_poste(jeu.positions[0], jeu.creneaux[1])
        self.assertEqual(equipe.nom, "Lynx")

    def test_attente_14h00(self):  # cas 3
        jeu = jeu_exemple()
        equipe = jeu.equipe_au_poste(jeu.positions[6], jeu.creneaux[0])
        self.assertEqual(equipe.nom, "Lynx")

    def test_tresor_16h00(self):  # cas 4
        jeu = jeu_exemple()
        equipe = jeu.equipe_au_poste(jeu.positions[5], jeu.creneaux[6])
        self.assertEqual(equipe.nom, "Lynx")

    def test_poste_libre(self):  # cas 5
        jeu = creer_jeu(2, 4, fin="17:00")
        jeu.calculer_rotation()
        self.assertIsNone(jeu.equipe_au_poste(jeu.positions[2], jeu.creneaux[0]))

    def test_autre_objet_poste(self):  # cas 6
        jeu = jeu_exemple()
        self.assertIsNone(jeu.equipe_au_poste(Poste("Corde"), jeu.creneaux[0]))

    def test_sans_rotation(self):  # cas 7
        jeu = creer_jeu(7, 6)
        self.assertIsNone(jeu.equipe_au_poste(jeu.postes[0], Creneau(h("14:00"))))


class TestLignesParPoste(unittest.TestCase):
    def test_jeu_exemple(self):  # cas 1
        lignes = lignes_par_poste(jeu_exemple())
        self.assertEqual(len(lignes), 64)
        self.assertEqual(lignes[0], "===== PLANNING PAR POSTE =====")
        self.assertEqual(lignes[2], "Corde")
        self.assertEqual(lignes[3], "  14h00-14h20  Loups")
        self.assertEqual(lignes[63], "  16h00-16h20  Loups")

    def test_postes_libres(self):  # cas 2
        jeu = creer_jeu(2, 4, fin="17:00")
        jeu.calculer_rotation()
        lignes = lignes_par_poste(jeu)
        self.assertEqual(len(lignes), 25)

    def test_1_equipe_1_poste(self):  # cas 3
        jeu = creer_jeu(1, 1, fin="14:20")
        jeu.calculer_rotation()
        attendu = ["===== PLANNING PAR POSTE =====", "", "P1", "  14h00-14h20  E1"]
        self.assertEqual(lignes_par_poste(jeu), attendu)


if __name__ == "__main__":
    unittest.main()

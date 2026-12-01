# Tests de l'enregistrement du planning (EF-02.3) : tui.ecrire_planning,
# utilisé par le choix 5 de la TUI et par le bouton « Enregistrer le planning » de la GUI.
# Lancement : python -m unittest test_planning

import os
import tempfile
import unittest

from tui import ecrire_planning, jeu_exemple, lignes_par_equipe, lignes_par_poste


class TestEcrirePlanning(unittest.TestCase):
    def setUp(self):
        self.jeu = jeu_exemple()
        self.jeu.calculer_rotation()
        self.dossier = tempfile.TemporaryDirectory()
        self.chemin = os.path.join(self.dossier.name, "planning.txt")

    def tearDown(self):
        self.dossier.cleanup()

    def lire(self):
        with open(self.chemin, encoding="utf-8") as fichier:
            return fichier.read()

    def test_contenu_du_fichier(self):
        ecrire_planning(self.jeu, self.chemin)
        attendu = ([self.jeu.nom, ""] + lignes_par_equipe(self.jeu) + [""]
                   + lignes_par_poste(self.jeu))
        self.assertEqual(self.lire().split("\n"), attendu)

    def test_fichier_existant_remplace(self):
        with open(self.chemin, "w", encoding="utf-8") as fichier:
            fichier.write("ancien contenu")
        ecrire_planning(self.jeu, self.chemin)
        self.assertNotIn("ancien contenu", self.lire())
        self.assertTrue(self.lire().startswith("La malédiction du capitaine Barbe-Grise\n"))

    def test_dossier_inexistant(self):
        chemin = os.path.join(self.dossier.name, "pas_de_dossier", "planning.txt")
        with self.assertRaises(OSError):
            ecrire_planning(self.jeu, chemin)


if __name__ == "__main__":
    unittest.main()

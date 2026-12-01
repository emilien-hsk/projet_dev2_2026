# Tests de la préparation du jeu (F-01) : GrandJeu.verifier_nom et tui.demander_heure.
# Chaque test reprend une ligne des tableaux de la page wiki « Spécifications ».
# Lancement : python -m unittest test_preparation

import unittest
from datetime import datetime
from unittest.mock import patch

from domaine import GrandJeu, Equipe, ErreurJeu
from tui import demander_heure

MESSAGE_AIDE = "Je n'ai pas compris. Écris l'heure comme 14:00 ou 14h00."


def h(texte):
    return datetime.strptime(texte, "%H:%M")


class TestVerifierNom(unittest.TestCase):
    def setUp(self):
        self.jeu = GrandJeu("Test", h("14:00"), h("17:30"))
        self.loups = Equipe("Loups")
        self.deja_la = [self.loups]

    def verifier_erreur(self, nom, deja_la, message):
        with self.assertRaises(ErreurJeu) as contexte:
            self.jeu.verifier_nom(nom, deja_la)
        self.assertEqual(str(contexte.exception), message)

    def test_nom_libre(self):  # cas 1
        self.assertEqual(self.jeu.verifier_nom("Aigles", self.deja_la), "Aigles")

    def test_espaces_retires(self):  # cas 2
        self.assertEqual(self.jeu.verifier_nom("  Aigles  ", self.deja_la), "Aigles")

    def test_nom_qui_commence_comme_un_autre(self):  # cas 3
        self.assertEqual(self.jeu.verifier_nom("Loups des bois", self.deja_la), "Loups des bois")

    def test_liste_vide(self):  # cas 4
        self.assertEqual(self.jeu.verifier_nom("Loups", []), "Loups")

    def test_doublon_en_minuscules(self):  # cas 5
        self.verifier_erreur("loups", self.deja_la, "« loups » existe déjà.")

    def test_doublon_en_majuscules_avec_espaces(self):  # cas 6
        self.verifier_erreur(" LOUPS ", self.deja_la, "« LOUPS » existe déjà.")

    def test_nom_vide(self):  # cas 7
        self.verifier_erreur("", self.deja_la, "le nom ne peut pas être vide.")

    def test_nom_fait_d_espaces(self):  # cas 8
        self.verifier_erreur("   ", [], "le nom ne peut pas être vide.")

    def test_deja_la_n_est_pas_modifiee(self):
        self.jeu.verifier_nom("Aigles", self.deja_la)
        with self.assertRaises(ErreurJeu):
            self.jeu.verifier_nom("loups", self.deja_la)
        self.assertEqual(len(self.deja_la), 1)
        self.assertIs(self.deja_la[0], self.loups)


class TestDemanderHeure(unittest.TestCase):
    def demander(self, reponses, defaut=None):
        """Appelle demander_heure avec les réponses tapées au clavier.

        Renvoie l'heure obtenue et le nombre de messages d'aide affichés.
        """
        with patch("builtins.input", side_effect=reponses), patch("builtins.print") as faux_print:
            heure = demander_heure("Heure : ", defaut)
        for appel in faux_print.call_args_list:
            self.assertEqual(appel.args, (MESSAGE_AIDE,))
        return heure, faux_print.call_count

    def test_format_deux_points(self):  # cas 1
        self.assertEqual(self.demander(["14:00"]), (h("14:00"), 0))

    def test_format_h(self):  # cas 2
        self.assertEqual(self.demander(["14h00"]), (h("14:00"), 0))

    def test_h_majuscule(self):  # cas 3
        self.assertEqual(self.demander(["14H30"]), (h("14:30"), 0))

    def test_heure_sans_minutes(self):  # cas 4
        self.assertEqual(self.demander(["14h"]), (h("14:00"), 0))

    def test_un_chiffre_et_espaces_autour(self):  # cas 5
        self.assertEqual(self.demander([" 9h5 "]), (h("09:05"), 0))

    def test_entree_seule_avec_defaut(self):  # cas 6
        self.assertEqual(self.demander([""], h("17:30")), (h("17:30"), 0))

    def test_heure_tapee_malgre_defaut(self):  # cas 7
        self.assertEqual(self.demander(["15h45"], h("17:30")), (h("15:45"), 0))

    def test_entree_seule_sans_defaut(self):  # cas 8
        self.assertEqual(self.demander(["", "14h"]), (h("14:00"), 1))

    def test_deux_reponses_incomprises(self):  # cas 9
        self.assertEqual(self.demander(["25h", "midi", "14h"]), (h("14:00"), 2))

    def test_minutes_impossibles(self):  # cas 10
        self.assertEqual(self.demander(["14:60", "23:59"]), (h("23:59"), 1))


if __name__ == "__main__":
    unittest.main()

# Tests de la sauvegarde du jeu (ENF-04) : persistance.sauvegarder et persistance.charger.
# Chaque test écrit dans un dossier temporaire, jamais dans la vraie sauvegarde.
# Lancement : python -m unittest test_persistance

import json
import os
import tempfile
import unittest
from datetime import datetime

from domaine import ErreurJeu, GrandJeu
from persistance import charger, jeu_vers_dict, sauvegarder
from tui import jeu_exemple, lignes_par_equipe, lignes_par_poste


def h(texte):
    return datetime.strptime(texte, "%H:%M")


def classement(jeu):
    return [(ligne.rang, ligne.equipe.nom, ligne.total) for ligne in jeu.classement()]


class TestSauvegarde(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.chemin = os.path.join(self.dossier.name, "sauvegarde.json")
        self.jeu = jeu_exemple()
        self.jeu.calculer_rotation()

    def tearDown(self):
        self.dossier.cleanup()

    def encoder(self, numero, valeur):
        passage = self.jeu.passages[numero]
        self.jeu.encoder_score(passage.equipe, passage.creneau, valeur, h("16:30"))

    def ecrire(self, contenu):
        with open(self.chemin, "w", encoding="utf-8") as fichier:
            fichier.write(contenu)

    def test_aller_retour_avec_scores(self):
        self.encoder(0, 7)
        self.encoder(1, 4)
        premier = self.jeu.passages[0]
        self.jeu.corriger_score(premier.equipe, premier.creneau, 9)
        sauvegarder(self.jeu, self.chemin)
        relu = charger(self.chemin)
        self.assertEqual((relu.nom, relu.debut, relu.fin),
                         (self.jeu.nom, self.jeu.debut, self.jeu.fin))
        self.assertEqual(lignes_par_equipe(relu), lignes_par_equipe(self.jeu))
        # Les fiches par poste ne sont justes que si les postes sont les mêmes objets
        self.assertEqual(lignes_par_poste(relu), lignes_par_poste(self.jeu))
        self.assertEqual(classement(relu), classement(self.jeu))
        self.assertEqual([p.score for p in relu.passages], [p.score for p in self.jeu.passages])
        self.assertEqual(relu.nombre_scores(), 2)

    def test_aller_retour_apres_fermeture_d_un_poste(self):  # F-06
        self.encoder(0, 7)
        self.jeu.fermer_poste(self.jeu.postes[0], h("14:45"))  # deux équipes au QG certains créneaux
        sauvegarder(self.jeu, self.chemin)
        relu = charger(self.chemin)
        self.assertEqual([p.ouvert for p in relu.postes], [p.ouvert for p in self.jeu.postes])
        self.assertFalse(relu.postes[0].ouvert)
        self.assertEqual(lignes_par_equipe(relu), lignes_par_equipe(self.jeu))
        self.assertEqual(lignes_par_poste(relu), lignes_par_poste(self.jeu))
        self.assertEqual(classement(relu), classement(self.jeu))

    def test_jeu_sans_rotation(self):
        jeu = GrandJeu("Sans rotation", h("09:00"), h("12:00"))
        jeu.ajouter_equipe("Loups")
        jeu.ajouter_poste("Corde")
        sauvegarder(jeu, self.chemin)
        relu = charger(self.chemin)
        self.assertFalse(relu.a_une_rotation())
        self.assertEqual([e.nom for e in relu.equipes], ["Loups"])
        self.assertEqual([p.nom for p in relu.postes], ["Corde"])

    def test_fichier_absent(self):
        self.assertIsNone(charger(self.chemin))

    def test_fichier_qui_n_est_pas_du_json(self):
        self.ecrire('{"version": 1, "nom": "coupé en pl')
        with self.assertRaises(ErreurJeu):
            charger(self.chemin)

    def test_donnee_manquante(self):
        donnees = jeu_vers_dict(self.jeu)
        del donnees["equipes"]
        self.ecrire(json.dumps(donnees))
        with self.assertRaises(ErreurJeu):
            charger(self.chemin)

    def test_score_hors_plage(self):
        donnees = jeu_vers_dict(self.jeu)
        donnees["rotation"]["passages"][0]["score"] = 11
        self.ecrire(json.dumps(donnees))
        with self.assertRaises(ErreurJeu) as contexte:
            charger(self.chemin)
        self.assertIn("entier de 0 à 10", str(contexte.exception))

    def test_remplace_l_ancienne_sauvegarde(self):
        sauvegarder(GrandJeu("Ancien", h("09:00"), h("12:00")), self.chemin)
        sauvegarder(self.jeu, self.chemin)
        self.assertEqual(charger(self.chemin).nom, self.jeu.nom)
        self.assertEqual(os.listdir(self.dossier.name), ["sauvegarde.json"])  # pas de .tmp

    def test_dossier_inexistant(self):
        chemin = os.path.join(self.dossier.name, "pas_de_dossier", "sauvegarde.json")
        with self.assertRaises(OSError):
            sauvegarder(self.jeu, chemin)

    def test_jeu_relu_reste_utilisable(self):
        self.encoder(0, 7)
        sauvegarder(self.jeu, self.chemin)
        relu = charger(self.chemin)
        second = relu.passages[1]
        relu.encoder_score(second.equipe, second.creneau, 5, h("14:05"))
        self.assertEqual(relu.nombre_scores(), 2)
        with self.assertRaises(ErreurJeu):
            relu.ajouter_equipe("Hiboux")  # des scores existent : ajout refusé
        self.assertIs(relu.passage_actuel(relu.equipes[0], h("14:25")).poste, relu.postes[1])


if __name__ == "__main__":
    unittest.main()

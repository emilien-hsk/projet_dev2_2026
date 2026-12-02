# Tests de la fermeture d'un poste pendant le jeu (F-06) : GrandJeu.fermer_poste,
# GrandJeu.recalculer_rotation et GrandJeu.equipes_au_poste.
# Lancement : python -m unittest test_imprevu

import unittest
from datetime import datetime

from domaine import ErreurJeu, GrandJeu
from tui import jeu_exemple, lignes_fermeture, lignes_par_poste


def h(texte):
    return datetime.strptime(texte, "%H:%M")


def etat(jeu):
    """Photo de la rotation : (équipe, créneau, poste, score) de chaque passage."""
    return [(p.equipe.nom, str(p.creneau), p.poste.nom, p.score) for p in jeu.passages]


def petit_jeu():
    # 3 équipes, 6 postes, 4 créneaux : il reste des postes libres sur chaque créneau
    # A : P1 P2 P3 P4 ; B : P2 P3 P4 P5 ; C : P3 P4 P5 P6
    jeu = GrandJeu("Petit", h("14:00"), h("15:20"))
    for nom in ["A", "B", "C"]:
        jeu.ajouter_equipe(nom)
    for nom in ["P1", "P2", "P3", "P4", "P5", "P6"]:
        jeu.ajouter_poste(nom)
    jeu.calculer_rotation()
    return jeu


class TestFermerPosteExemple(unittest.TestCase):
    # Exemple : 7 équipes, 6 postes, tous les créneaux sont pleins
    def setUp(self):
        self.jeu = jeu_exemple()
        self.jeu.calculer_rotation()
        self.corde = self.jeu.postes[0]
        loups = self.jeu.equipes[0]
        premier = self.jeu.passages_de(loups)[0]  # Loups à Corde, 14h00
        self.jeu.encoder_score(loups, premier.creneau, 8, h("14:45"))
        self.commences = [p for p in self.jeu.passages if p.creneau.a_commence(h("14:45"))]
        self.avant = etat(self.jeu)
        self.deplaces = self.jeu.fermer_poste(self.corde, h("14:45"))

    def test_poste_ferme(self):  # EF-06.1
        self.assertFalse(self.corde.ouvert)

    def test_epreuves_commencees_inchangees(self):  # EF-06.5, créneau en cours compris
        apres = etat(self.jeu)
        for i, p in enumerate(self.jeu.passages):
            if p in self.commences:
                self.assertEqual(apres[i], self.avant[i])
        self.assertEqual(self.jeu.nombre_scores(), 1)

    def test_plus_aucune_epreuve_a_venir_au_poste_ferme(self):  # EF-06.7
        for p in self.jeu.passages:
            if not p.creneau.a_commence(h("14:45")):
                self.assertIsNot(p.poste, self.corde)

    def test_equipes_replacees_au_qg(self):
        # Créneaux pleins : aucune place libre, les équipes passent leur tour au QG
        self.assertEqual([(p.equipe.nom, str(p.creneau), p.poste.nom) for p in self.deplaces],
                         [("Faucons", "15h00-15h20", "Attente (QG)"),
                          ("Renards", "15h20-15h40", "Attente (QG)"),
                          ("Castors", "15h40-16h00", "Attente (QG)"),
                          ("Aigles", "16h00-16h20", "Attente (QG)")])

    def test_seules_les_equipes_deplacees_changent(self):
        apres = etat(self.jeu)
        changes = [i for i in range(len(apres)) if apres[i] != self.avant[i]]
        self.assertEqual([self.jeu.passages[i] for i in changes], self.deplaces)

    def test_jamais_deux_equipes_sur_un_poste_simple(self):  # EF-06.6 (EF-02.2)
        for creneau in self.jeu.creneaux:
            for poste in self.jeu.postes:
                self.assertLessEqual(len(self.jeu.equipes_au_poste(poste, creneau)), 1)

    def test_plusieurs_equipes_au_qg(self):
        qg = self.jeu.positions[-1]
        creneau = self.jeu.creneaux[3]  # 15h00-15h20 : Faucons rejoint Renards, déjà au QG
        self.assertEqual([e.nom for e in self.jeu.equipes_au_poste(qg, creneau)],
                         ["Renards", "Faucons"])

    def test_nouvelle_rotation_complete_refusee(self):
        # 7 équipes pour 5 postes ouverts : seul le replacement de F-06 est possible
        with self.assertRaises(ErreurJeu):
            self.jeu.calculer_rotation()
        self.assertEqual(self.jeu.nombre_scores(), 1)  # rien n'est perdu


class TestCalculerRotationApresFermeture(unittest.TestCase):
    def test_poste_ferme_ignore(self):
        jeu = petit_jeu()
        p4 = jeu.postes[3]
        jeu.fermer_poste(p4, h("14:10"))
        jeu.calculer_rotation()  # nouveau départ : le poste reste fermé
        self.assertEqual([p.nom for p in jeu.positions], ["P1", "P2", "P3", "P5", "P6"])
        self.assertNotIn(p4, [p.poste for p in jeu.passages])


class TestFermerPosteAvecPlacesLibres(unittest.TestCase):
    def test_equipe_envoyee_sur_un_poste_libre_jamais_fait(self):
        jeu = petit_jeu()
        p4 = jeu.postes[3]
        deplaces = jeu.fermer_poste(p4, h("14:10"))
        self.assertEqual([(p.equipe.nom, str(p.creneau), p.poste.nom) for p in deplaces],
                         [("C", "14h20-14h40", "P1"),
                          ("B", "14h40-15h00", "P1"),
                          ("A", "15h00-15h20", "Attente (QG)")])  # A a déjà fait P1, P2, P3
        self.assertIs(jeu.positions[-1], deplaces[-1].poste)  # le QG est ajouté aux positions
        for equipe in jeu.equipes:
            postes = [p.poste for p in jeu.passages_de(equipe)]
            self.assertEqual(len(postes), len(set(postes)))  # EF-02.8 : jamais deux fois

    def test_poste_sans_equipe_a_venir(self):
        jeu = petit_jeu()
        p1 = jeu.postes[0]  # seul A y passe, à 14h00
        avant = etat(jeu)
        self.assertEqual(jeu.fermer_poste(p1, h("14:10")), [])
        self.assertEqual(etat(jeu), avant)
        self.assertFalse(p1.ouvert)


class TestAffichageApresFermeture(unittest.TestCase):
    def setUp(self):
        self.jeu = jeu_exemple()
        self.jeu.calculer_rotation()
        self.corde = self.jeu.postes[0]
        self.deplaces = self.jeu.fermer_poste(self.corde, h("14:45"))

    def test_planning_par_poste(self):
        lignes = lignes_par_poste(self.jeu)
        self.assertEqual(len(lignes), 1 + 7 * (2 + 7))  # même nombre de lignes qu'avant
        debut = lignes.index("Corde (fermé)")
        self.assertEqual(lignes[debut + 1:debut + 8],
                         ["  14h00-14h20  Loups", "  14h20-14h40  Lynx", "  14h40-15h00  Ours",
                          "  15h00-15h20  (libre)", "  15h20-15h40  (libre)",
                          "  15h40-16h00  (libre)", "  16h00-16h20  (libre)"])
        self.assertIn("  15h00-15h20  Renards, Faucons", lignes)  # deux équipes au QG

    def test_message_de_fermeture(self):
        self.assertEqual(lignes_fermeture(self.corde, h("14:45"), self.deplaces)[:3],
                         ["===== POSTE « Corde » FERMÉ À 14h45 =====",
                          "Équipes replacées (les autres gardent leur planning) :",
                          "  Faucons : 15h00-15h20  Attente (QG) au lieu de Corde"])
        self.assertEqual(lignes_fermeture(self.corde, h("14:45"), [])[1],
                         "Aucune équipe n'y était encore attendue : les plannings ne changent pas.")


class TestFermerPosteRefus(unittest.TestCase):
    def verifier_refus(self, jeu, poste, message):
        avant = etat(jeu)
        ouverts = [p.ouvert for p in jeu.postes]
        with self.assertRaises(ErreurJeu) as contexte:
            jeu.fermer_poste(poste, h("14:45"))
        self.assertEqual(str(contexte.exception), message)
        self.assertEqual(etat(jeu), avant)
        self.assertEqual([p.ouvert for p in jeu.postes], ouverts)

    def test_sans_rotation(self):
        jeu = jeu_exemple()
        self.verifier_refus(jeu, jeu.postes[0], "il faut d'abord calculer la rotation.")

    def test_deja_ferme(self):
        jeu = jeu_exemple()
        jeu.calculer_rotation()
        jeu.fermer_poste(jeu.postes[0], h("14:45"))
        self.verifier_refus(jeu, jeu.postes[0], "le poste « Corde » est déjà fermé.")

    def test_poste_d_attente(self):
        jeu = jeu_exemple()
        jeu.calculer_rotation()
        self.verifier_refus(jeu, jeu.positions[-1],
                            "« Attente (QG) » n'est pas un poste qu'on peut fermer.")

    def test_dernier_poste_ouvert(self):
        jeu = GrandJeu("Deux postes", h("14:00"), h("15:00"))
        jeu.ajouter_equipe("Loups")
        jeu.ajouter_poste("Corde")
        jeu.ajouter_poste("Boussole")
        jeu.calculer_rotation()
        jeu.fermer_poste(jeu.postes[0], h("14:05"))
        self.verifier_refus(jeu, jeu.postes[1],
                            "« Boussole » est le dernier poste ouvert : on ne peut pas le fermer.")


if __name__ == "__main__":
    unittest.main()

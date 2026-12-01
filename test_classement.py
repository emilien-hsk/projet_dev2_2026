# Tests du classement des équipes (F-05) : Classement.lignes.
# Chaque test reprend une ligne du tableau de la page wiki « Spécifications ».
# Lancement : python -m unittest test_classement

import unittest
from datetime import datetime

from domaine import Classement, Creneau, Equipe, Passage, Poste


def preparer(scores_par_equipe):
    """Crée les équipes et leurs passages à partir d'un dict {nom: [scores]}.

    Un score None représente un passage sans score encodé.
    Renvoie (equipes, passages), dans l'ordre du dict.
    """
    poste = Poste("Corde")
    creneau = Creneau(datetime.strptime("14:00", "%H:%M"))
    equipes = []
    passages = []
    for nom, scores in scores_par_equipe.items():
        equipe = Equipe(nom)
        equipes.append(equipe)
        for score in scores:
            passage = Passage(equipe, poste, creneau)
            passage.score = score
            passages.append(passage)
    return equipes, passages


def resultat(scores_par_equipe):
    """Renvoie les lignes du classement sous forme de (rang, nom, total)."""
    equipes, passages = preparer(scores_par_equipe)
    lignes = Classement(equipes, passages).lignes()
    return [(ligne.rang, ligne.equipe.nom, ligne.total) for ligne in lignes]


class TestLignes(unittest.TestCase):
    def test_deux_equipes(self):  # cas 1
        self.assertEqual(resultat({"A": [7, 8], "B": [9, 4]}),
                         [(1, "A", 15), (2, "B", 13)])

    def test_nouveau_score_change_l_ordre(self):  # cas 2
        self.assertEqual(resultat({"A": [7, 8], "B": [9, 4, 10]}),
                         [(1, "B", 23), (2, "A", 15)])

    def test_ex_aequo(self):  # cas 3
        self.assertEqual(resultat({"A": [10], "B": [8], "C": [8], "D": [5]}),
                         [(1, "A", 10), (2, "B", 8), (2, "C", 8), (4, "D", 5)])

    def test_aucun_score(self):  # cas 4
        self.assertEqual(resultat({"A": [], "B": [], "C": []}),
                         [(1, "A", 0), (1, "B", 0), (1, "C", 0)])

    def test_scores_none_ignores(self):  # cas 5
        self.assertEqual(resultat({"A": [None, 6], "B": [None]}),
                         [(1, "A", 6), (2, "B", 0)])

    def test_aucune_equipe(self):  # cas 6
        self.assertEqual(resultat({}), [])

    def test_listes_non_modifiees(self):
        equipes, passages = preparer({"A": [3], "B": [9]})
        equipes_avant = list(equipes)
        passages_avant = list(passages)
        Classement(equipes, passages).lignes()
        self.assertEqual(equipes, equipes_avant)  # B est 1re, mais la liste garde son ordre
        self.assertEqual(passages, passages_avant)
        self.assertEqual([p.score for p in passages], [3, 9])


if __name__ == "__main__":
    unittest.main()

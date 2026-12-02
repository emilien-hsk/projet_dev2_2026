# Domaine de l'application : les données et les règles des grands jeux.
# Pas de print ni d'input ici : en cas de problème, on lève une ErreurJeu
# et c'est l'interface (tui.py ou gui.py) qui affiche le message.

from datetime import timedelta
from enum import Enum

DUREE_CRENEAU = timedelta(minutes=20)


class ErreurJeu(Exception):
    pass


class EtatPassage(Enum):
    A_VENIR = "à venir"
    EN_COURS = "en cours"
    JOUE = "jouée"


class Equipe:
    def __init__(self, nom):
        self.nom = nom


class Poste:
    def __init__(self, nom, attente=False):
        self.nom = nom
        self.attente = attente  # True seulement pour le poste d'attente au QG
        self.ouvert = True  # False quand Fennec ferme le poste pendant le jeu (F-06)

    def fermer(self):
        self.ouvert = False

    def rouvrir(self):
        self.ouvert = True


class Creneau:
    def __init__(self, debut):
        self.debut = debut
        self.fin = debut + DUREE_CRENEAU

    def __str__(self):
        return f"{self.debut:%Hh%M}-{self.fin:%Hh%M}"

    def contient(self, instant):
        """Indique si l'instant tombe pendant ce créneau (début compris, fin exclue)."""
        return self.debut <= instant < self.fin

    def a_commence(self, instant):
        """Indique si ce créneau a déjà commencé à cet instant."""
        return instant >= self.debut


class Passage:
    # Une équipe qui se trouve à un poste pendant un créneau
    SCORE_MIN = 0
    SCORE_MAX = 10

    def __init__(self, equipe, poste, creneau):
        self.equipe = equipe
        self.poste = poste
        self.creneau = creneau
        self.score = None  # pas encore de score annoncé

    def etat(self, maintenant):
        """Donne l'état de l'épreuve à un instant donné (EF-03.3).

        PRE : maintenant est un datetime du même jour que les heures du jeu
              (le 1er janvier 1900, comme les heures lues par l'interface).
        POST : renvoie EtatPassage.EN_COURS si creneau.debut <= maintenant
               < creneau.fin ; EtatPassage.JOUE si maintenant >= creneau.fin ;
               EtatPassage.A_VENIR si maintenant < creneau.debut.
               Le passage n'est pas modifié.
        RAISES : rien.
        """
        if self.creneau.contient(maintenant):
            return EtatPassage.EN_COURS
        if self.creneau.a_commence(maintenant):
            return EtatPassage.JOUE
        return EtatPassage.A_VENIR

    def peut_recevoir_score(self, maintenant):
        # pas de score au poste d'attente, ni avant le début du créneau
        return not self.poste.attente and self.creneau.a_commence(maintenant)

    def _verifier_valeur(self, valeur):
        # score = entier entre 0 et 10 (RM-02), True/False refusés
        if (isinstance(valeur, bool) or not isinstance(valeur, int)
                or not Passage.SCORE_MIN <= valeur <= Passage.SCORE_MAX):
            raise ErreurJeu(f"le score doit être un nombre entier de {Passage.SCORE_MIN} "
                            f"à {Passage.SCORE_MAX}.")

    def encoder_score(self, valeur):
        """EF-04.1 à EF-04.4

        PRE : pas au poste d'attente, créneau commencé (vérifié par GrandJeu).
        POST : self.score = valeur si valeur est valide et qu'il n'y avait
               pas encore de score, sinon rien ne change.
        RAISES : ErreurJeu si valeur n'est pas un entier de 0 à 10,
                 ErreurJeu s'il y a déjà un score.
        """
        self._verifier_valeur(valeur)
        if self.score is not None:
            raise ErreurJeu(f"cette épreuve a déjà un score ({self.score}). Corrige-le si besoin.")
        self.score = valeur

    def corriger_score(self, valeur):
        """EF-04.5, RM-10

        PRE : /
        POST : self.score = valeur si valeur est valide et qu'il y avait déjà
               un score (l'ancien ne compte plus nulle part), sinon rien ne change.
        RAISES : ErreurJeu si valeur n'est pas un entier de 0 à 10,
                 ErreurJeu s'il n'y a pas encore de score.
        """
        self._verifier_valeur(valeur)
        if self.score is None:
            raise ErreurJeu("cette épreuve n'a pas encore de score à corriger.")
        self.score = valeur


class LigneClassement:
    # Une ligne du classement : le rang, l'équipe et son total de points
    def __init__(self, rang, equipe, total):
        self.rang = rang
        self.equipe = equipe
        self.total = total


class Classement:
    def __init__(self, equipes, passages):
        self.equipes = equipes
        self.passages = passages

    def lignes(self):
        """Calcule le classement des équipes à partir des scores encodés (F-05).

        PRE : self.equipes est une liste d'Equipe ; chaque passage de
              self.passages a un score None ou entier de 0 à 10.
        POST : renvoie une nouvelle liste de LigneClassement, une par équipe
               de self.equipes, triée par total décroissant.
               Le total d'une équipe est la somme de ses scores encodés
               (0 si elle n'en a aucun ; les scores None sont ignorés).
               Le rang vaut 1 + le nombre d'équipes qui ont un total
               strictement plus grand : des équipes à égalité ont le même
               rang (ex aequo, QO-02) et gardent l'ordre de self.equipes.
               self.equipes et self.passages ne sont pas modifiées.
        RAISES : rien.
        """
        totaux = []
        for equipe in self.equipes:
            total = 0
            for p in self.passages:
                if p.equipe is equipe and p.score is not None:
                    total += p.score
            totaux.append((equipe, total))
        # Le tri de Python est stable : à égalité, l'ordre des équipes est gardé
        totaux.sort(key=lambda paire: paire[1], reverse=True)

        lignes = []
        for position, (equipe, total) in enumerate(totaux, start=1):
            if lignes and total == lignes[-1].total:
                rang = lignes[-1].rang  # ex aequo avec l'équipe précédente
            else:
                rang = position
            lignes.append(LigneClassement(rang, equipe, total))
        return lignes


class GrandJeu:
    def __init__(self, nom, debut, fin):
        if fin <= debut:
            raise ErreurJeu("l'heure de fin doit être après l'heure de début.")
        self.nom = nom
        self.debut = debut
        self.fin = fin
        self.equipes = []
        self.postes = []
        self.positions = []  # les postes + le poste d'attente s'il y en a un
        self.creneaux = []
        self.passages = []

    def ajouter_equipe(self, nom):
        nom = self.verifier_nom(nom, self.equipes)
        self._preparer_changement()
        self.equipes.append(Equipe(nom))

    def ajouter_poste(self, nom):
        nom = self.verifier_nom(nom, self.postes)
        self._preparer_changement()
        self.postes.append(Poste(nom))

    def _preparer_changement(self):
        """Prépare l'ajout d'une équipe ou d'un poste.

        PRE : /
        POST : la rotation éventuelle est effacée (positions, creneaux et
               passages sont vides) : elle ne correspondrait plus aux équipes
               et aux postes, il faudra la recalculer.
        RAISES : ErreurJeu si un score est déjà encodé (il serait perdu) ;
                 dans ce cas, rien ne change.
        """
        if self.nombre_scores() > 0:
            raise ErreurJeu("des scores sont déjà encodés : on ne peut plus "
                            "ajouter d'équipe ni de poste.")
        self.positions = []
        self.creneaux = []
        self.passages = []

    def verifier_nom(self, nom, deja_la):
        """Nettoie un nom d'équipe ou de poste et vérifie qu'il est utilisable.

        PRE : nom est une chaîne (str) ; deja_la est une liste d'objets qui ont
              un attribut nom de type str (les équipes ou les postes du jeu).
        POST : renvoie nom sans les espaces du début et de la fin. Ce nom n'est
               pas vide et il est différent, sans tenir compte des majuscules,
               du nom de chaque élément de deja_la. deja_la n'est pas modifiée.
        RAISES : ErreurJeu si le nom nettoyé est vide ;
                 ErreurJeu si un élément de deja_la porte déjà ce nom
                 (majuscules ignorées).
        """
        nom = nom.strip()
        if nom == "":
            raise ErreurJeu("le nom ne peut pas être vide.")
        for element in deja_la:
            if element.nom.lower() == nom.lower():
                raise ErreurJeu(f"« {nom} » existe déjà.")
        return nom

    def calculer_rotation(self):
        """Calcule la rotation des équipes entre les postes (F-02).

        PRE : les noms des équipes et des postes sont uniques et
              self.debut < self.fin (garanti par ajouter_equipe,
              ajouter_poste et le constructeur).
        POST : avec E équipes et P postes ouverts (un poste fermé par
               fermer_poste n'est plus utilisé), si 1 <= E <= P + 1 et si au
               moins un créneau de 20 minutes tient entre self.debut et self.fin :
               - self.positions = les P postes ouverts, suivis d'un poste
                 « Attente (QG) » si E = P + 1 ; self.postes est inchangé ;
               - self.creneaux = k créneaux consécutifs à partir de self.debut,
                 où k = le plus petit entre le nombre de positions et le
                 nombre de créneaux de 20 minutes qui finissent au plus tard
                 à self.fin ;
               - self.passages = k × E passages : au créneau t, l'équipe i est
                 à la position (i + t) modulo le nombre de positions. Deux
                 équipes ne sont donc jamais au même endroit sur un créneau,
                 et une équipe ne passe jamais deux fois au même endroit.
               Les résultats d'un calcul précédent sont remplacés.
               En cas d'erreur, positions, creneaux et passages sont inchangés.
        RAISES : ErreurJeu si E = 0 ou P = 0 ; ErreurJeu si E > P + 1 ;
                 ErreurJeu si aucun créneau de 20 minutes ne tient.
        """
        # Rotation en décalage : au créneau t, l'équipe i va à la position
        # (i + t) % nombre de positions. Deux équipes ne sont donc jamais
        # au même poste en même temps, et personne ne refait un poste.
        ouverts = [poste for poste in self.postes if poste.ouvert]
        nb_equipes = len(self.equipes)
        nb_postes = len(ouverts)
        if nb_equipes == 0 or nb_postes == 0:
            raise ErreurJeu("il faut au moins une équipe et un poste.")
        if nb_equipes > nb_postes + 1:
            raise ErreurJeu(f"{nb_equipes} équipes pour {nb_postes} postes, c'est trop. "
                            "Il faut au maximum une équipe de plus que de postes.")

        positions = list(ouverts)
        if nb_equipes > nb_postes:
            positions.append(Poste("Attente (QG)", attente=True))

        # Un créneau par position au maximum, sans dépasser l'heure de fin
        creneaux = []
        debut = self.debut
        while len(creneaux) < len(positions) and debut + DUREE_CRENEAU <= self.fin:
            creneaux.append(Creneau(debut))
            debut = debut + DUREE_CRENEAU
        if len(creneaux) == 0:
            raise ErreurJeu("le jeu est trop court pour un créneau de 20 minutes.")

        passages = []
        for t in range(len(creneaux)):
            for i in range(nb_equipes):
                poste = positions[(i + t) % len(positions)]
                passages.append(Passage(self.equipes[i], poste, creneaux[t]))

        self.positions = positions
        self.creneaux = creneaux
        self.passages = passages

    def a_une_rotation(self):
        return len(self.passages) > 0

    def nombre_scores(self):
        """Compte les scores déjà encodés.

        PRE : /
        POST : renvoie le nombre de passages dont le score n'est pas None
               (0 si la rotation n'est pas calculée). Le jeu n'est pas modifié.
        RAISES : rien.
        """
        return len([p for p in self.passages if p.score is not None])

    def passages_de(self, equipe):
        return [p for p in self.passages if p.equipe is equipe]

    def equipe_au_poste(self, poste, creneau):
        """Indique quelle équipe occupe un poste pendant un créneau (EF-02.3).

        PRE : poste est un objet de self.positions et creneau un objet de
              self.creneaux (comparés par identité, pas par nom).
        POST : renvoie l'équipe du passage qui a ce poste et ce créneau,
               ou None si le poste est libre pendant ce créneau (moins
               d'équipes que de postes) ou si la rotation n'est pas calculée.
               Il y a au plus un tel passage (aucune collision, F-02).
               Le jeu n'est pas modifié.
        RAISES : rien.
        """
        for p in self.passages:
            if p.poste is poste and p.creneau is creneau:
                return p.equipe
        return None  # personne à ce poste pendant ce créneau

    def equipes_au_poste(self, poste, creneau):
        """Donne toutes les équipes présentes à un poste pendant un créneau (F-06).

        PRE : poste est un objet de self.positions et creneau un objet de
              self.creneaux (comparés par identité, pas par nom).
        POST : renvoie la liste des équipes des passages qui ont ce poste et
               ce créneau, dans l'ordre de self.passages : liste vide si le
               poste est libre ou si la rotation n'est pas calculée, une équipe
               au plus pour un poste simple, et parfois plusieurs au poste
               d'attente après la fermeture d'un poste (voir recalculer_rotation).
               Le jeu n'est pas modifié.
        RAISES : rien.
        """
        return [p.equipe for p in self.passages if p.poste is poste and p.creneau is creneau]

    def fermer_poste(self, poste, maintenant):
        """Ferme un poste pendant le jeu et replace les équipes qui y étaient attendues (F-06).

        PRE : maintenant est un datetime du même jour que les heures du jeu.
        POST : poste.ouvert vaut False (EF-06.1) et les épreuves à venir sont
               recalculées par recalculer_rotation(maintenant) ; renvoie la liste
               des passages déplacés. Si le recalcul échoue, le poste est rouvert
               et rien ne change.
        RAISES : ErreurJeu si la rotation n'est pas calculée ; si poste n'est pas
                 un poste de self.postes (le poste d'attente ne se ferme pas) ;
                 s'il est déjà fermé ; si c'est le dernier poste ouvert.
                 Dans ces cas, rien ne change.
        """
        if not self.a_une_rotation():
            raise ErreurJeu("il faut d'abord calculer la rotation.")
        if poste not in self.postes:
            raise ErreurJeu(f"« {poste.nom} » n'est pas un poste qu'on peut fermer.")
        if not poste.ouvert:
            raise ErreurJeu(f"le poste « {poste.nom} » est déjà fermé.")
        if len([p for p in self.postes if p.ouvert]) == 1:
            raise ErreurJeu(f"« {poste.nom} » est le dernier poste ouvert : "
                            "on ne peut pas le fermer.")
        poste.fermer()
        try:
            return self.recalculer_rotation(maintenant)
        except ErreurJeu:
            poste.rouvrir()  # jamais de poste fermé sans planning qui en tienne compte
            raise

    def recalculer_rotation(self, maintenant):
        """Replace les équipes attendues à un poste fermé (EF-06.3, EF-06.5 à EF-06.7).

        PRE : maintenant est un datetime du même jour que les heures du jeu.
        POST : les passages des créneaux déjà commencés à maintenant (celui en
               cours compris : les équipes sont sur place, QO-15) et tous les
               scores sont inchangés (RM-05). Chaque passage d'un créneau à venir
               dont le poste est fermé change de poste :
               - le premier poste ouvert de self.positions, libre pendant ce
                 créneau, que l'équipe ne fait ni avant ni après (EF-02.2, EF-02.8) ;
               - sinon le poste d'attente, ajouté à self.positions s'il n'y était
                 pas : l'équipe passe son tour au QG, même si elle y passe déjà
                 (le QG peut accueillir plusieurs équipes, QO-13 et QO-17).
               Plus aucun passage à venir n'est à un poste fermé (EF-06.7) et
               les autres passages ne changent pas : les fiches déjà imprimées
               des autres équipes restent justes. Renvoie la liste des passages
               déplacés, dans l'ordre de self.passages (vide si aucun).
        RAISES : rien.
        """
        attente = None
        for position in self.positions:
            if position.attente:
                attente = position
        if attente is None:
            attente = Poste("Attente (QG)", attente=True)

        deplaces = []
        for p in self.passages:
            if p.poste.ouvert or p.creneau.a_commence(maintenant):
                continue  # poste ouvert, ou épreuve déjà commencée : on n'y touche pas
            nouveau = self._poste_libre(p.equipe, p.creneau)
            p.poste = nouveau if nouveau is not None else attente
            deplaces.append(p)

        if attente not in self.positions and any(p.poste is attente for p in deplaces):
            self.positions.append(attente)
        return deplaces

    def _poste_libre(self, equipe, creneau):
        # Premier poste ouvert, libre pendant ce créneau, que l'équipe ne fait jamais
        faits_par_l_equipe = [p.poste for p in self.passages_de(equipe)]
        occupes = [p.poste for p in self.passages if p.creneau is creneau]
        for poste in self.positions:
            if (not poste.attente and poste.ouvert
                    and poste not in faits_par_l_equipe and poste not in occupes):
                return poste
        return None

    def creneau_a(self, maintenant):
        """Renvoie le créneau en cours à cet instant, ou None s'il n'y en a pas."""
        for creneau in self.creneaux:
            if creneau.contient(maintenant):
                return creneau
        return None

    def passage_actuel(self, equipe, maintenant):
        """Trouve où se trouve une équipe à un instant donné (EF-03.1, EF-03.5).

        PRE : equipe est une équipe du jeu (un objet de self.equipes) ;
              maintenant est un datetime du même jour que les heures du jeu.
        POST : renvoie le passage de equipe dont le créneau contient maintenant
               (début compris, fin exclue) ; ce passage peut être au poste
               d'attente. Renvoie None si aucun créneau ne contient maintenant
               (avant le début du jeu, après la fin du dernier créneau, ou
               rotation pas encore calculée). Le jeu n'est pas modifié.
        RAISES : rien.
        """
        for p in self.passages_de(equipe):
            if p.creneau.contient(maintenant):
                return p
        return None

    def passage_suivant(self, equipe, maintenant):
        """Trouve la prochaine épreuve d'une équipe (EF-03.2).

        PRE : equipe est une équipe du jeu (un objet de self.equipes) ;
              maintenant est un datetime du même jour que les heures du jeu.
        POST : renvoie le premier passage de equipe, dans l'ordre des créneaux,
               dont le créneau commence strictement après maintenant.
               Renvoie None si l'équipe n'a plus d'épreuve à venir (dernier
               créneau en cours ou jeu terminé) ou si la rotation n'est pas
               calculée. Le jeu n'est pas modifié.
        RAISES : rien.
        """
        for p in self.passages_de(equipe):
            if not p.creneau.a_commence(maintenant):
                return p
        return None

    def passage_de(self, equipe, creneau):
        for p in self.passages:
            if p.equipe is equipe and p.creneau is creneau:
                return p
        raise ErreurJeu(f"« {equipe.nom} » n'a pas d'épreuve pendant le créneau {creneau}.")

    def passages_a_noter(self, maintenant):
        """ENF-05

        PRE : maintenant est un datetime du même jour que les heures du jeu.
        POST : renvoie la liste des passages sans score, hors poste d'attente,
               dont le créneau a commencé (liste vide si pas de rotation).
        RAISES : /
        """
        return [p for p in self.passages
                if p.score is None and p.peut_recevoir_score(maintenant)]

    def encoder_score(self, equipe, creneau, valeur, maintenant):
        passage = self.passage_de(equipe, creneau)
        if not passage.peut_recevoir_score(maintenant):
            if passage.poste.attente:
                raise ErreurJeu("le poste d'attente ne rapporte pas de points.")
            raise ErreurJeu(f"cette épreuve n'a pas encore commencé (début à {creneau.debut:%Hh%M}).")
        passage.encoder_score(valeur)

    def corriger_score(self, equipe, creneau, valeur):
        self.passage_de(equipe, creneau).corriger_score(valeur)

    def classement(self):
        """Renvoie les lignes du classement, recalculé à partir des scores actuels."""
        return Classement(self.equipes, self.passages).lignes()

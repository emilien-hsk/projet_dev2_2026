# Persistance : enregistre le grand jeu dans un fichier JSON et le relit (ENF-04).
# Comme dans domaine.py, ni print ni input : en cas de problème, on lève une
# ErreurJeu et c'est l'interface (tui.py ou gui.py) qui affiche le message.

import json
import os
from datetime import datetime

from domaine import Creneau, ErreurJeu, GrandJeu, Passage, Poste

# Le fichier est rangé à côté du programme, quel que soit le dossier d'où on le lance
FICHIER_SAUVEGARDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sauvegarde.json")
VERSION_FORMAT = 1


def _heure(texte):
    # "14:20" -> datetime du 1er janvier 1900, comme les heures lues par les interfaces
    return datetime.strptime(texte, "%H:%M")


def _nom_de(poste):
    # Le poste d'attente est noté None : un vrai poste pourrait s'appeler « Attente (QG) »
    return None if poste.attente else poste.nom


def jeu_vers_dict(jeu):
    """Traduit le jeu en données simples, prêtes à être écrites en JSON.

    PRE : jeu est un GrandJeu.
    POST : renvoie un dict qui ne contient que des str, int, None, listes et
           dicts : la version du format, le nom et les heures (« HH:MM ») du jeu,
           les noms des équipes, les postes (nom, ouvert ou fermé) et la
           rotation (None si elle n'est
           pas calculée). Dans la rotation, le poste d'attente est noté None et
           chaque passage donne son équipe, son poste, l'heure de début de son
           créneau et son score (None s'il n'est pas encodé).
           Le jeu n'est pas modifié.
    RAISES : rien.
    """
    rotation = None
    if jeu.a_une_rotation():
        rotation = {
            "positions": [_nom_de(poste) for poste in jeu.positions],
            "creneaux": [f"{creneau.debut:%H:%M}" for creneau in jeu.creneaux],
            "passages": [{"equipe": p.equipe.nom,
                          "poste": _nom_de(p.poste),
                          "creneau": f"{p.creneau.debut:%H:%M}",
                          "score": p.score}
                         for p in jeu.passages],
        }
    return {
        "version": VERSION_FORMAT,
        "nom": jeu.nom,
        "debut": f"{jeu.debut:%H:%M}",
        "fin": f"{jeu.fin:%H:%M}",
        "equipes": [equipe.nom for equipe in jeu.equipes],
        "postes": [{"nom": poste.nom, "ouvert": poste.ouvert} for poste in jeu.postes],
        "rotation": rotation,
    }


def jeu_depuis_dict(donnees):
    """Reconstruit un jeu à partir des données d'une sauvegarde.

    PRE : donnees a la forme renvoyée par jeu_vers_dict.
    POST : renvoie un nouveau GrandJeu identique au jeu sauvegardé : mêmes
           heures, équipes, postes (ouverts ou fermés ; ouvert si l'information
           manque), rotation et scores. Les positions et les
           passages renvoient aux objets Equipe, Poste et Creneau de ce jeu
           (domaine.py les compare par identité). Les noms repassent par
           ajouter_equipe et ajouter_poste, les scores par Passage.encoder_score :
           ils sont donc vérifiés comme s'ils étaient encodés à la main.
    RAISES : ErreurJeu si la version du format est inconnue, si une donnée est
             refusée par le domaine (heure de fin avant le début, nom vide ou en
             double, score qui n'est pas un entier de 0 à 10), si un passage
             renvoie à un poste absent des positions ou si un score est donné
             au poste d'attente.
             KeyError, TypeError, ValueError ou AttributeError si les données
             n'ont pas la bonne forme (charger les traduit en ErreurJeu).
    """
    if donnees["version"] != VERSION_FORMAT:
        raise ErreurJeu(f"format de sauvegarde inconnu (version {donnees['version']}).")
    jeu = GrandJeu(donnees["nom"], _heure(donnees["debut"]), _heure(donnees["fin"]))
    for nom in donnees["equipes"]:
        jeu.ajouter_equipe(nom)
    for poste in donnees["postes"]:
        jeu.ajouter_poste(poste["nom"])
        if not poste.get("ouvert", True):  # poste fermé pendant le jeu (F-06)
            jeu.postes[-1].fermer()

    rotation = donnees["rotation"]
    if rotation is None:
        return jeu

    equipes = {equipe.nom: equipe for equipe in jeu.equipes}
    postes = {poste.nom: poste for poste in jeu.postes}
    attente = Poste("Attente (QG)", attente=True)
    positions = [attente if nom is None else postes[nom] for nom in rotation["positions"]]
    creneaux = {texte: Creneau(_heure(texte)) for texte in rotation["creneaux"]}

    passages = []
    for donnee in rotation["passages"]:
        poste = attente if donnee["poste"] is None else postes[donnee["poste"]]
        if poste not in positions:
            raise ErreurJeu(f"le poste « {poste.nom} » ne fait pas partie de la rotation.")
        passage = Passage(equipes[donnee["equipe"]], poste, creneaux[donnee["creneau"]])
        if donnee["score"] is not None:
            if poste.attente:
                raise ErreurJeu("un score est donné au poste d'attente.")
            passage.encoder_score(donnee["score"])  # vérifie l'entier de 0 à 10
        passages.append(passage)

    jeu.positions = positions
    jeu.creneaux = list(creneaux.values())
    jeu.passages = passages
    return jeu


def sauvegarder(jeu, chemin=None):
    """Enregistre le jeu dans un fichier JSON, sans risque de fichier à moitié écrit (ENF-04).

    PRE : jeu est un GrandJeu ; chemin est None (= FICHIER_SAUVEGARDE) ou un
          chemin de fichier (str).
    POST : le fichier chemin contient le jeu au format de jeu_vers_dict, en
           UTF-8, et remplace la sauvegarde précédente. Le jeu est d'abord écrit
           dans chemin + ".tmp", forcé sur le disque (fsync), puis renommé en
           chemin (os.replace) : si l'ordinateur s'arrête pendant l'écriture,
           l'ancienne sauvegarde reste entière. Le jeu n'est pas modifié.
    RAISES : OSError si le fichier ne peut pas être écrit (dossier absent,
             disque plein, droits insuffisants) ; la sauvegarde précédente est
             alors gardée.
    """
    if chemin is None:
        chemin = FICHIER_SAUVEGARDE
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as fichier:
        json.dump(jeu_vers_dict(jeu), fichier, ensure_ascii=False, indent=2)
        fichier.flush()
        os.fsync(fichier.fileno())  # les données sont vraiment sur le disque
    os.replace(temporaire, chemin)  # remplacement en une seule opération


def charger(chemin=None):
    """Relit le jeu sauvegardé (ENF-04).

    PRE : chemin est None (= FICHIER_SAUVEGARDE) ou un chemin de fichier (str).
    POST : renvoie None si le fichier n'existe pas ; sinon renvoie le GrandJeu
           reconstruit par jeu_depuis_dict. Le fichier n'est pas modifié.
    RAISES : ErreurJeu si le fichier ne peut pas être lu ou si son contenu
             n'est pas une sauvegarde valide.
    """
    if chemin is None:
        chemin = FICHIER_SAUVEGARDE
    if not os.path.exists(chemin):
        return None
    try:
        with open(chemin, encoding="utf-8") as fichier:
            return jeu_depuis_dict(json.load(fichier))
    except ErreurJeu as erreur:
        raise ErreurJeu(f"la sauvegarde {chemin} est abîmée ({erreur})")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ErreurJeu(f"la sauvegarde {chemin} est abîmée ou illisible.")

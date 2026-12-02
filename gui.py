# Interface graphique (Tkinter) des grands jeux.
# Lancement : python gui.py
# Les règles sont dans domaine.py : ici on ne fait qu'afficher et appeler le jeu.

import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox

from domaine import GrandJeu, ErreurJeu
from persistance import charger, sauvegarder
from tui import (FIN_PAR_DEFAUT, ecrire_planning, heure_actuelle, jeu_exemple,
                 lignes_par_equipe, lignes_par_poste, lignes_classement, lignes_fermeture,
                 lignes_suivi)

jeu = None  # le grand jeu en cours (None tant qu'il n'est pas créé)
suivi_affiche = False  # True quand la zone de texte montre le suivi du jeu
INTERVALLE_SUIVI_MS = 30000  # le suivi affiché se recalcule toutes les 30 secondes (EF-03.4)


def lire_heure(texte, defaut):
    # "14:00", "14h00" ou "14h" -> datetime ; vide -> defaut
    texte = texte.strip().lower()
    if texte == "":
        return defaut
    texte = texte.replace("h", ":")
    if texte.endswith(":"):
        texte = texte + "00"
    try:
        return datetime.strptime(texte, "%H:%M")
    except ValueError:
        raise ErreurJeu(f"je ne comprends pas l'heure « {texte} » (écris 14:00 ou 14h00).")


def afficher(lignes, suivi=False):
    # suivi=True seulement pour le suivi du jeu : c'est lui qui se met à jour tout seul
    global suivi_affiche
    suivi_affiche = suivi
    zone_texte.delete("1.0", tk.END)
    zone_texte.insert(tk.END, "\n".join(lignes))


def message(texte, erreur=False):
    if erreur:
        label_message.config(text="Oups, " + str(texte), fg="red")
    else:
        label_message.config(text=texte, fg="green")


def sauvegarder_jeu():
    # Après chaque changement : le jeu survit à un arrêt brutal de l'ordinateur (ENF-04)
    try:
        sauvegarder(jeu)
    except OSError as erreur:
        message(f"le jeu n'a pas pu être sauvegardé ({erreur.strerror}).", True)


def afficher_equipes_et_postes():
    afficher(["Équipes : " + ", ".join(e.nom for e in jeu.equipes),
              "Postes : " + ", ".join(p.nom for p in jeu.postes)])


def confirmer_remplacement():
    # Remplacer un jeu qui a des scores les ferait perdre : on demande d'abord
    if jeu is None or jeu.nombre_scores() == 0:
        return True
    return messagebox.askyesno("Remplacer le jeu ?",
                               f"Le jeu « {jeu.nom} » a {jeu.nombre_scores()} score(s) "
                               "encodé(s). Le remplacer les efface. Continuer ?")


def rotation_prete():
    if jeu is None or not jeu.a_une_rotation():
        message("il faut d'abord créer le jeu et calculer la rotation.", True)
        return False
    return True


# ---------- Callbacks (appelées par Tkinter quand on clique) ----------

# Clic sur "Créer le jeu"
def creer_jeu():
    global jeu
    try:
        debut = lire_heure(entree_debut.get(), None)
        if debut is None:
            raise ErreurJeu("il faut une heure de début.")
        fin = lire_heure(entree_fin.get(), FIN_PAR_DEFAUT)
        nouveau = GrandJeu(entree_nom.get(), debut, fin)
        if not confirmer_remplacement():
            message("Jeu en cours gardé.")
            return
        jeu = nouveau
        vider_scores()
        message(f"Jeu « {jeu.nom} » créé. Ajoute les équipes et les postes.")
        afficher([])
        sauvegarder_jeu()
    except ErreurJeu as erreur:
        message(erreur, True)


# Clic sur "Charger l'exemple"
def charger_exemple():
    global jeu
    if not confirmer_remplacement():
        message("Jeu en cours gardé.")
        return
    jeu = jeu_exemple()
    vider_scores()
    message("Exemple chargé (7 équipes, 6 postes). Clique sur « Calculer la rotation ».")
    afficher_equipes_et_postes()
    sauvegarder_jeu()


# Clic sur "Ajouter l'équipe"
def ajouter_equipe():
    if jeu is None:
        message("crée d'abord le jeu.", True)
        return
    try:
        avait_rotation = jeu.a_une_rotation()
        jeu.ajouter_equipe(entree_equipe.get())  # efface la rotation (voir domaine.py)
        entree_equipe.delete(0, tk.END)
        message_ajout("Équipe ajoutée.", avait_rotation)
        afficher(["Équipes : " + ", ".join(e.nom for e in jeu.equipes)])
        sauvegarder_jeu()
    except ErreurJeu as erreur:
        message(erreur, True)


# Clic sur "Ajouter le poste"
def ajouter_poste():
    if jeu is None:
        message("crée d'abord le jeu.", True)
        return
    try:
        avait_rotation = jeu.a_une_rotation()
        jeu.ajouter_poste(entree_poste.get())  # efface la rotation (voir domaine.py)
        entree_poste.delete(0, tk.END)
        message_ajout("Poste ajouté.", avait_rotation)
        afficher(["Postes : " + ", ".join(p.nom for p in jeu.postes)])
        sauvegarder_jeu()
    except ErreurJeu as erreur:
        message(erreur, True)


def message_ajout(texte, avait_rotation):
    # Après un ajout, la rotation calculée avant n'existe plus : on le dit
    if avait_rotation:
        vider_scores()
        message(texte + " La rotation a été effacée : recalcule-la.")
    else:
        message(texte)


# Clic sur "Calculer la rotation"
def calculer_rotation():
    if jeu is None:
        message("crée d'abord le jeu.", True)
        return
    nb_scores = jeu.nombre_scores()
    if nb_scores > 0:
        # Recalculer la rotation remplace tous les passages, donc tous les scores
        if not messagebox.askyesno("Recalculer la rotation ?",
                                   f"{nb_scores} score(s) déjà encodé(s). Recalculer la "
                                   "rotation les efface. Continuer ?"):
            message("Rotation inchangée.")
            return
    try:
        jeu.calculer_rotation()
        vider_scores()  # les lignes affichées concernaient l'ancienne rotation
        message(f"Rotation prête : {len(jeu.equipes)} équipes, {len(jeu.creneaux)} créneaux.")
        afficher(lignes_par_equipe(jeu))
        sauvegarder_jeu()
    except ErreurJeu as erreur:
        message(erreur, True)


# Clic sur "Planning équipes"
def voir_planning_equipes():
    if rotation_prete():
        afficher(lignes_par_equipe(jeu))


# Clic sur "Planning postes"
def voir_planning_postes():
    if rotation_prete():
        afficher(lignes_par_poste(jeu))


# Clic sur "Enregistrer le planning" : on choisit où enregistrer le fichier
def enregistrer_planning():
    if not rotation_prete():
        return
    chemin = filedialog.asksaveasfilename(title="Enregistrer le planning",
                                          initialfile="planning.txt",
                                          defaultextension=".txt",
                                          filetypes=[("Fichier texte", "*.txt")])
    if not chemin:
        return  # on a cliqué sur Annuler
    try:
        ecrire_planning(jeu, chemin)
        message(f"Planning enregistré dans {chemin}, prêt à imprimer.")
    except OSError as erreur:
        message(f"impossible d'enregistrer le planning ({erreur.strerror}).", True)


# Clic sur "Classement"
def voir_classement():
    if rotation_prete():
        afficher(lignes_classement(jeu))


# Clic sur "Suivi"
def voir_suivi():
    if not rotation_prete():
        return
    try:
        maintenant = lire_heure(entree_heure.get(), heure_actuelle())
        afficher(lignes_suivi(jeu, maintenant), suivi=True)
        message("Suivi affiché : il se met à jour tout seul toutes les 30 secondes.")
    except ErreurJeu as erreur:
        message(erreur, True)


# Clic sur "Fermer le poste" (imprévu, F-06) : à l'heure de la case Heure de la partie 2
def fermer_un_poste():
    if not rotation_prete():
        return
    try:
        maintenant = lire_heure(entree_heure.get(), heure_actuelle())
        nom = entree_fermer.get().strip()
        trouves = [p for p in jeu.postes if p.ouvert and p.nom.lower() == nom.lower()]
        if len(trouves) == 0:
            raise ErreurJeu(f"aucun poste ouvert ne s'appelle « {nom} ».")
        poste = trouves[0]
        if not messagebox.askyesno("Fermer le poste ?",
                                   f"Fermer le poste « {poste.nom} » à {maintenant:%Hh%M} ? "
                                   "Les équipes qui y sont encore attendues seront replacées."):
            message("Poste gardé ouvert.")
            return
        deplaces = jeu.fermer_poste(poste, maintenant)
    except ErreurJeu as erreur:
        message(erreur, True)
        return
    entree_fermer.delete(0, tk.END)
    message(f"Poste « {poste.nom} » fermé : {len(deplaces)} équipe(s) replacée(s).")
    afficher(lignes_fermeture(poste, maintenant, deplaces) + [""] + lignes_par_poste(jeu))
    if cadre_lignes.winfo_children():
        afficher_creneau()  # la zone des scores montre les nouveaux postes
    sauvegarder_jeu()


# Appelée toutes les 30 secondes par Tkinter (fenetre.after), sans clic de Fennec (EF-03.4)
def rafraichir_suivi():
    if suivi_affiche and jeu is not None and jeu.a_une_rotation():
        try:
            maintenant = lire_heure(entree_heure.get(), heure_actuelle())
            position = zone_texte.yview()[0]  # on garde l'endroit où on a fait défiler le texte
            afficher(lignes_suivi(jeu, maintenant), suivi=True)
            zone_texte.yview_moveto(position)
        except ErreurJeu:
            pass  # heure mal écrite : l'erreur s'affichera au prochain clic sur « Suivi »
    fenetre.after(INTERVALLE_SUIVI_MS, rafraichir_suivi)


# Au démarrage : on propose de reprendre le jeu sauvegardé, s'il y en a un (ENF-04)
def reprendre_jeu():
    global jeu
    try:
        sauve = charger()
    except ErreurJeu as erreur:
        message(f"{erreur} Elle sera remplacée au prochain enregistrement.", True)
        return
    if sauve is None:
        return
    if not messagebox.askyesno("Reprendre le jeu ?",
                               f"Un jeu sauvegardé a été trouvé : « {sauve.nom} » "
                               f"({sauve.nombre_scores()} score(s)). Le reprendre ?"):
        return
    jeu = sauve
    message(f"Jeu « {jeu.nom} » repris ({jeu.nombre_scores()} score(s)).")
    if jeu.a_une_rotation():
        afficher(lignes_par_equipe(jeu))
    else:
        afficher_equipes_et_postes()


numero_creneau = 0  # le créneau affiché dans la partie 3 (juste pour l'affichage)
TEXTE_CRENEAU = "(clique sur « Encoder les scores »)"


def effacer_lignes():
    for widget in cadre_lignes.winfo_children():
        widget.destroy()


def vider_scores():
    # Nouveau jeu ou nouvelle rotation : les lignes affichées ne sont plus valables
    global numero_creneau
    numero_creneau = 0
    effacer_lignes()
    label_creneau.config(text=TEXTE_CRENEAU)


def afficher_creneau():
    # Une ligne par équipe du créneau : "équipe au poste" + une case pour le score
    effacer_lignes()  # on efface les lignes du créneau d'avant
    creneau = jeu.creneaux[numero_creneau]
    label_creneau.config(text=f"Créneau {numero_creneau + 1}/{len(jeu.creneaux)} : {creneau}")
    ligne = 0
    for equipe in jeu.equipes:
        passage = jeu.passage_de(equipe, creneau)
        if passage.poste.attente:
            continue  # pas de score au poste d'attente
        tk.Label(cadre_lignes, text=f"{equipe.nom} au poste {passage.poste.nom}",
                 width=30, anchor="w").grid(row=ligne, column=0)
        entree = tk.Entry(cadre_lignes, width=4)
        entree.grid(row=ligne, column=1)
        if passage.score is not None:
            entree.insert(0, str(passage.score))
        # on donne le passage et la case à la callback (comme les coordonnées dans la grille du TP)
        bouton = tk.Button(cadre_lignes, text="OK",
                           command=lambda p=passage, e=entree: valider_score(p, e))
        bouton.grid(row=ligne, column=2)
        # Entrée dans la case = clic sur OK
        entree.bind("<Return>", lambda event, p=passage, e=entree: valider_score(p, e))
        ligne = ligne + 1


# Clic sur "Encoder les scores" : on se place sur le créneau de l'heure choisie
def ouvrir_scores():
    global numero_creneau
    if not rotation_prete():
        return
    try:
        maintenant = lire_heure(entree_heure.get(), heure_actuelle())
    except ErreurJeu as erreur:
        message(erreur, True)
        return
    creneau = jeu.creneau_a(maintenant)
    if creneau is not None:
        numero_creneau = jeu.creneaux.index(creneau)
    elif maintenant >= jeu.creneaux[-1].fin:
        numero_creneau = len(jeu.creneaux) - 1  # jeu fini : les derniers scores à encoder
    else:
        numero_creneau = 0  # jeu pas encore commencé
    afficher_creneau()


# Clic sur "◀"
def creneau_precedent():
    global numero_creneau
    if rotation_prete() and numero_creneau > 0:
        numero_creneau = numero_creneau - 1
        afficher_creneau()


# Clic sur "▶"
def creneau_suivant():
    global numero_creneau
    if rotation_prete() and numero_creneau < len(jeu.creneaux) - 1:
        numero_creneau = numero_creneau + 1
        afficher_creneau()


# Clic sur "OK" à côté d'une équipe (ou Entrée dans sa case)
def valider_score(passage, entree):
    try:
        maintenant = lire_heure(entree_heure.get(), heure_actuelle())
        try:
            valeur = int(entree.get().strip())
        except ValueError:
            raise ErreurJeu("le score doit être un nombre entier de 0 à 10.")
        if passage.score is None:
            jeu.encoder_score(passage.equipe, passage.creneau, valeur, maintenant)
            message(f"Score de {passage.equipe.nom} enregistré.")
            sauvegarder_jeu()
        elif passage.score != valeur:
            jeu.corriger_score(passage.equipe, passage.creneau, valeur)
            message(f"Score de {passage.equipe.nom} corrigé.")
            sauvegarder_jeu()
        else:
            message(f"Score de {passage.equipe.nom} inchangé ({valeur}).")
    except ErreurJeu as erreur:
        message(erreur, True)


# ---------- La fenêtre ----------

fenetre = tk.Tk()
fenetre.title("Grands jeux des Hérons")

# 1) Préparer le jeu
cadre_jeu = tk.LabelFrame(fenetre, text="1. Préparer le jeu")
cadre_jeu.pack(fill="x", padx=10, pady=5)

tk.Label(cadre_jeu, text="Nom :").grid(row=0, column=0)
entree_nom = tk.Entry(cadre_jeu)
entree_nom.grid(row=0, column=1)
tk.Label(cadre_jeu, text="Début :").grid(row=0, column=2)
entree_debut = tk.Entry(cadre_jeu, width=7)
entree_debut.grid(row=0, column=3)
tk.Label(cadre_jeu, text="Fin (vide = 17h30) :").grid(row=0, column=4)
entree_fin = tk.Entry(cadre_jeu, width=7)
entree_fin.grid(row=0, column=5)
tk.Button(cadre_jeu, text="Créer le jeu", command=creer_jeu).grid(row=0, column=6)
tk.Button(cadre_jeu, text="Charger l'exemple", command=charger_exemple).grid(row=0, column=7)

tk.Label(cadre_jeu, text="Équipe :").grid(row=1, column=0)
entree_equipe = tk.Entry(cadre_jeu)
entree_equipe.grid(row=1, column=1)
tk.Button(cadre_jeu, text="Ajouter l'équipe", command=ajouter_equipe).grid(row=1, column=2, columnspan=2)

tk.Label(cadre_jeu, text="Poste :").grid(row=2, column=0)
entree_poste = tk.Entry(cadre_jeu)
entree_poste.grid(row=2, column=1)
tk.Button(cadre_jeu, text="Ajouter le poste", command=ajouter_poste).grid(row=2, column=2, columnspan=2)

tk.Button(cadre_jeu, text="Calculer la rotation", command=calculer_rotation).grid(row=1, column=6, rowspan=2, columnspan=2)

# 2) Voir
cadre_voir = tk.LabelFrame(fenetre, text="2. Voir")
cadre_voir.pack(fill="x", padx=10, pady=5)

tk.Button(cadre_voir, text="Planning équipes", command=voir_planning_equipes).pack(side="left")
tk.Button(cadre_voir, text="Planning postes", command=voir_planning_postes).pack(side="left")
tk.Button(cadre_voir, text="Enregistrer le planning", command=enregistrer_planning).pack(side="left")
tk.Button(cadre_voir, text="Classement", command=voir_classement).pack(side="left")
tk.Button(cadre_voir, text="Suivi", command=voir_suivi).pack(side="left")
tk.Label(cadre_voir, text="   Heure (vide = maintenant) :").pack(side="left")
entree_heure = tk.Entry(cadre_voir, width=7)
entree_heure.pack(side="left")

# 3) Scores
cadre_score = tk.LabelFrame(fenetre, text="3. Encoder ou corriger un score")
cadre_score.pack(fill="x", padx=10, pady=5)

cadre_navigation = tk.Frame(cadre_score)
cadre_navigation.pack(fill="x")
tk.Button(cadre_navigation, text="Encoder les scores", command=ouvrir_scores).pack(side="left")
tk.Button(cadre_navigation, text="◀", command=creneau_precedent).pack(side="left", padx=(20, 0))
label_creneau = tk.Label(cadre_navigation, text=TEXTE_CRENEAU, width=30)
label_creneau.pack(side="left")
tk.Button(cadre_navigation, text="▶", command=creneau_suivant).pack(side="left")
tk.Label(cadre_navigation, text="   Score de 0 à 10, puis OK ou Entrée").pack(side="left")

cadre_lignes = tk.Frame(cadre_score)  # les lignes des équipes viennent ici
cadre_lignes.pack(fill="x", pady=5)

# 4) Imprévu (F-06)
cadre_imprevu = tk.LabelFrame(fenetre, text="4. Imprévu : fermer un poste")
cadre_imprevu.pack(fill="x", padx=10, pady=5)

tk.Label(cadre_imprevu, text="Poste à fermer :").pack(side="left")
entree_fermer = tk.Entry(cadre_imprevu)
entree_fermer.pack(side="left")
tk.Button(cadre_imprevu, text="Fermer le poste", command=fermer_un_poste).pack(side="left")
tk.Label(cadre_imprevu, text="   à l'heure de la case Heure (partie 2) ; "
                             "les équipes attendues sont replacées").pack(side="left")

# Message (vert = ok, rouge = erreur) et zone d'affichage
label_message = tk.Label(fenetre, text="Crée un jeu ou charge l'exemple pour commencer.")
label_message.pack(pady=5)

zone_texte = tk.Text(fenetre, width=90, height=15, font=("Courier", 10))
zone_texte.pack(padx=10, pady=5)

fenetre.after(0, reprendre_jeu)  # dès que la fenêtre est ouverte
fenetre.after(INTERVALLE_SUIVI_MS, rafraichir_suivi)  # premier rafraîchissement du suivi
fenetre.mainloop()

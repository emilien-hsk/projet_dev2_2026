# Interface graphique (Tkinter) des grands jeux des Hérons.
# Lancement : python gui.py
# Les règles sont dans domaine.py : ici on ne fait qu'afficher et appeler le jeu.
# Aucune bibliothèque externe : l'outil doit fonctionner au QG sans connexion Internet.

import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from domaine import ErreurJeu, EtatPassage, GrandJeu
from persistance import charger, sauvegarder
from tui import (FIN_PAR_DEFAUT, ecrire_planning, heure_actuelle, jeu_exemple,
                 lignes_fermeture)

INTERVALLE_SUIVI_S = 30  # le suivi affiché se recalcule toutes les 30 secondes (EF-03.4)

# ---------- Charte graphique ----------
# Gris-bleu du héron pour la structure, sarcelle pour l'action, ambre pour « maintenant ».
FOND = "#EEF2F5"
CARTE = "#FFFFFF"
BORD = "#D9E1E7"
BORD_FORT = "#B7C4CE"
ENCRE = "#1C2B36"
ENCRE_DOUCE = "#5B6B78"
MARINE = "#17313F"
MARINE_CLAIR = "#24485A"
TEXTE_LATERAL = "#B9CAD4"
ACCENT = "#1B7F8C"
ACCENT_FONCE = "#14646F"
ACCENT_PALE = "#DDF0F2"
AMBRE = "#E8A33D"
AMBRE_PALE = "#FCEFD6"
AMBRE_FONCE = "#7A4E00"
VERT = "#2E8B57"
VERT_PALE = "#DDF1E5"
VERT_FONCE = "#1F6B43"
ROUGE = "#C0392B"
ROUGE_PALE = "#F8DEDA"
GRIS_PALE = "#E4E9ED"
SURVOL = "#F3F6F8"

# Une teinte par poste (fond, texte), toujours la même pour un poste donné
COULEURS_POSTES = [
    ("#CFE8EC", "#0F4F59"), ("#FBE5B8", "#6F4600"), ("#E1DDF5", "#3A2F7D"),
    ("#F9D9D2", "#82291A"), ("#D5EBD3", "#1F5A25"), ("#D2E3F7", "#17437A"),
    ("#F6D6E6", "#7E2155"), ("#E6EBC6", "#505A10"),
]
COULEUR_ATTENTE = (GRIS_PALE, "#4A5964")
MEDAILLES = {1: "#F2C14E", 2: "#C9D2D9", 3: "#E0A878"}

NAVIGATION = [("preparer", "Préparer"), ("planning", "Planning"),
              ("suivi", "Suivi en direct"), ("scores", "Scores"),
              ("classement", "Classement"), ("imprevu", "Imprévu")]

TITRES = {
    "preparer": ("Préparer le jeu",
                 "Crée le jeu, ajoute les équipes et les postes, puis calcule la rotation."),
    "planning": ("Planning", "Où se trouve chaque équipe, créneau par créneau."),
    "suivi": ("Suivi en direct",
              "Où est chaque équipe maintenant, et où elle va ensuite. "
              "Mise à jour toutes les 30 secondes."),
    "scores": ("Scores", "Encode ou corrige les scores donnés par les animateurs."),
    "classement": ("Classement", "Total des scores encodés pour chaque équipe."),
    "imprevu": ("Imprévu", "Ferme un poste et replace les équipes qui y étaient attendues."),
}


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


def points(n):
    return f"{n} pt" if n in (0, 1) else f"{n} pts"


def activer_dpi():
    # Sous Windows, évite une fenêtre floue sur les écrans à forte densité de pixels
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def rect_arrondi(canvas, x1, y1, x2, y2, rayon, **options):
    points = [x1 + rayon, y1, x2 - rayon, y1, x2, y1, x2, y1 + rayon,
              x2, y2 - rayon, x2, y2, x2 - rayon, y2, x1 + rayon, y2,
              x1, y2, x1, y2 - rayon, x1, y1 + rayon, x1, y1]
    return canvas.create_polygon(points, smooth=True, **options)


class ZoneDefilante(tk.Frame):
    """Une zone qui défile verticalement ; les widgets se placent dans .interieur."""

    def __init__(self, parent, fond, pas):
        super().__init__(parent, bg=fond)
        self.canvas = tk.Canvas(self, bg=fond, highlightthickness=0, bd=0, yscrollincrement=pas)
        self.barre = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.barre.set)
        self.barre.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.interieur = tk.Frame(self.canvas, bg=fond)
        self.identifiant = self.canvas.create_window((0, 0), window=self.interieur, anchor="nw")
        self.interieur.bind("<Configure>", self._contenu_change)
        self.canvas.bind("<Configure>", self._largeur_change)

    def _contenu_change(self, evenement):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _largeur_change(self, evenement):
        self.canvas.itemconfigure(self.identifiant, width=evenement.width)

    def defiler(self, pas):
        if self.canvas.yview() != (0.0, 1.0):  # rien à faire si tout est visible
            self.canvas.yview_scroll(pas, "units")


class Application:
    def __init__(self):
        self.jeu = None  # le grand jeu en cours (None tant qu'il n'est pas créé)
        self.page = "preparer"
        self.numero_creneau = 0  # le créneau affiché dans la page Scores
        self.positionner_scores = True  # True : aller au créneau de l'heure choisie
        self.vue_planning = "equipes"
        self.heure_suivi = None
        self.secondes = 0

        self.fenetre = tk.Tk()
        self.fenetre.title("Grands jeux des Hérons")
        self.echelle = max(1.0, min(3.0, self.fenetre.winfo_fpixels("1i") / 96))
        self.fenetre.geometry(f"{self.px(1280)}x{self.px(820)}")
        self.fenetre.minsize(self.px(1040), self.px(680))
        self.fenetre.configure(bg=FOND)

        self._polices()
        self._styles()
        self._construire()
        self.aller("preparer")

        for evenement in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.fenetre.bind_all(evenement, self._molette)
        for numero, (cle, _) in enumerate(NAVIGATION, start=1):
            self.fenetre.bind_all(f"<Control-Key-{numero}>", lambda e, c=cle: self.aller(c))

        self.fenetre.after(0, self.reprendre_jeu)  # dès que la fenêtre est ouverte
        self.fenetre.after(1000, self._tick)

    # ---------- Outils d'affichage ----------

    def px(self, valeur):
        return int(round(valeur * self.echelle))

    def _polices(self):
        disponibles = set(tkfont.families())
        famille = next((nom for nom in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter",
                                        "Ubuntu", "Noto Sans", "DejaVu Sans")
                        if nom in disponibles), "Helvetica")
        self.f = {
            "titre": (famille, 22, "bold"),
            "grand": (famille, 13, "bold"),
            "h2": (famille, 12, "bold"),
            "corps": (famille, 10),
            "gras": (famille, 10, "bold"),
            "petit": (famille, 9),
            "petit_gras": (famille, 9, "bold"),
            "horloge": (famille, 20, "bold"),
            "score": (famille, 14, "bold"),
        }

    def _styles(self):
        px, f = self.px, self.f
        s = ttk.Style(self.fenetre)
        s.theme_use("clam")
        s.configure(".", font=f["corps"], background=FOND, foreground=ENCRE)

        boutons = [("Primaire", ACCENT, "#FFFFFF", ACCENT, ACCENT_FONCE),
                   ("Secondaire", CARTE, ENCRE, BORD_FORT, SURVOL),
                   ("Danger", ROUGE, "#FFFFFF", ROUGE, "#A02E22"),
                   ("Segment", CARTE, ENCRE_DOUCE, BORD_FORT, SURVOL),
                   ("SegmentActif", ACCENT_PALE, ACCENT_FONCE, ACCENT, ACCENT_PALE)]
        for nom, fond, texte, bord, survol in boutons:
            style = f"{nom}.TButton"
            s.configure(style, background=fond, foreground=texte, bordercolor=bord,
                        lightcolor=fond, darkcolor=fond, borderwidth=1,
                        padding=(px(16), px(9)), font=f["gras"])
            s.map(style,
                  background=[("disabled", GRIS_PALE), ("active", survol)],
                  foreground=[("disabled", ENCRE_DOUCE)],
                  bordercolor=[("disabled", GRIS_PALE)],
                  lightcolor=[("disabled", GRIS_PALE), ("active", survol)],
                  darkcolor=[("disabled", GRIS_PALE), ("active", survol)])

        s.configure("TEntry", fieldbackground=CARTE, foreground=ENCRE, bordercolor=BORD,
                    lightcolor=BORD, darkcolor=BORD, padding=(px(8), px(7)), insertcolor=ENCRE)
        s.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)], fieldbackground=[("disabled", GRIS_PALE)],
              foreground=[("disabled", ENCRE_DOUCE)])
        s.configure("TCombobox", fieldbackground=CARTE, background=CARTE, foreground=ENCRE,
                    bordercolor=BORD, lightcolor=BORD, darkcolor=BORD, arrowcolor=ENCRE_DOUCE,
                    padding=(px(8), px(7)))
        s.map("TCombobox", fieldbackground=[("readonly", CARTE)],
              selectbackground=[("readonly", CARTE)], selectforeground=[("readonly", ENCRE)],
              bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)])
        self.fenetre.option_add("*TCombobox*Listbox.font", f["corps"])
        self.fenetre.option_add("*TCombobox*Listbox.selectBackground", ACCENT_PALE)
        self.fenetre.option_add("*TCombobox*Listbox.selectForeground", ENCRE)

        for sens in ("Vertical", "Horizontal"):
            s.configure(f"{sens}.TScrollbar", background=BORD, troughcolor=FOND, bordercolor=FOND,
                        lightcolor=BORD, darkcolor=BORD, arrowcolor=ENCRE_DOUCE, gripcount=0)
            s.map(f"{sens}.TScrollbar", background=[("active", "#C3CED6")])

        s.configure("Liste.Treeview", background=CARTE, fieldbackground=CARTE, foreground=ENCRE,
                    rowheight=px(32), borderwidth=0, font=f["corps"])
        s.layout("Liste.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.map("Liste.Treeview", background=[("selected", ACCENT_PALE)],
              foreground=[("selected", ENCRE)])

    def carte(self, parent, titre=None):
        # Un bloc blanc à fin liseré ; cadre.compte est le petit texte à droite du titre
        cadre = tk.Frame(parent, bg=CARTE, highlightbackground=BORD, highlightcolor=BORD,
                         highlightthickness=1, bd=0)
        if titre:
            entete = tk.Frame(cadre, bg=CARTE)
            entete.pack(fill="x", padx=self.px(20), pady=(self.px(18), 0))
            tk.Label(entete, text=titre, font=self.f["h2"], bg=CARTE, fg=ENCRE).pack(side="left")
            cadre.compte = tk.Label(entete, text="", font=self.f["petit_gras"], bg=CARTE,
                                    fg=ENCRE_DOUCE)
            cadre.compte.pack(side="right")
        corps = tk.Frame(cadre, bg=CARTE)
        corps.pack(fill="both", expand=True, padx=self.px(20), pady=self.px(16))
        return cadre, corps

    def couleur_poste(self, poste):
        if poste.attente or self.jeu is None or poste not in self.jeu.postes:
            return COULEUR_ATTENTE
        return COULEURS_POSTES[self.jeu.postes.index(poste) % len(COULEURS_POSTES)]

    def pastille_poste(self, parent, poste):
        # Le nom du poste dans sa couleur
        fond, encre = self.couleur_poste(poste)
        texte = "Au QG, en attente" if poste.attente else poste.nom
        if not poste.ouvert:
            texte += " (fermé)"
        return tk.Label(parent, text=texte, font=self.f["gras"], bg=fond, fg=encre,
                        padx=self.px(10), pady=self.px(4))

    # ---------- Construction de la fenêtre ----------

    def _construire(self):
        fenetre, px = self.fenetre, self.px
        fenetre.columnconfigure(1, weight=1)
        fenetre.rowconfigure(0, weight=1)
        self._construire_barre_laterale()

        droite = tk.Frame(fenetre, bg=FOND)
        droite.grid(row=0, column=1, sticky="nsew")
        droite.columnconfigure(0, weight=1)
        droite.rowconfigure(1, weight=1)
        self._construire_entete(droite)

        self.zone = tk.Frame(droite, bg=FOND)
        self.zone.grid(row=1, column=0, sticky="nsew", padx=px(28), pady=(0, px(16)))
        self.zone.columnconfigure(0, weight=1)
        self.zone.rowconfigure(0, weight=1)
        self._construire_statut(droite)

        self.pages, self.contenus, self.vides, self.textes_vides = {}, {}, {}, {}
        fabriques = {"preparer": self._page_preparer, "planning": self._page_planning,
                     "suivi": self._page_suivi, "scores": self._page_scores,
                     "classement": self._page_classement, "imprevu": self._page_imprevu}
        for cle, _ in NAVIGATION:
            page = tk.Frame(self.zone, bg=FOND)
            page.grid(row=0, column=0, sticky="nsew")
            page.columnconfigure(0, weight=1)
            page.rowconfigure(0, weight=1)
            self.pages[cle] = page
            if cle == "preparer":
                fabriques[cle](page)
                continue
            contenu = tk.Frame(page, bg=FOND)
            contenu.grid(row=0, column=0, sticky="nsew")
            fabriques[cle](contenu)
            self.contenus[cle] = contenu
            self._creer_etat_vide(page, cle)

        self.message("Crée un jeu ou charge l'exemple pour commencer.", info=True)

    def _construire_barre_laterale(self):
        px, f = self.px, self.f
        lateral = tk.Frame(self.fenetre, bg=MARINE, width=px(244))
        lateral.grid(row=0, column=0, sticky="ns")
        lateral.pack_propagate(False)

        marque = tk.Frame(lateral, bg=MARINE)
        marque.pack(fill="x", padx=px(22), pady=(px(28), px(26)))
        monogramme = tk.Canvas(marque, width=px(44), height=px(44), bg=MARINE, highlightthickness=0)
        rect_arrondi(monogramme, 0, 0, px(44), px(44), px(12), fill=ACCENT)
        monogramme.create_text(px(22), px(22), text="H", fill="#FFFFFF", font=(f["titre"][0], 18, "bold"))
        monogramme.pack(side="left")
        textes = tk.Frame(marque, bg=MARINE)
        textes.pack(side="left", padx=(px(12), 0))
        tk.Label(textes, text="Les Hérons", font=f["grand"], bg=MARINE, fg="#FFFFFF").pack(anchor="w")
        tk.Label(textes, text="Grands jeux", font=f["petit"], bg=MARINE, fg=TEXTE_LATERAL).pack(anchor="w")

        self.nav = {}
        for cle, texte in NAVIGATION:
            self._item_navigation(lateral, cle, texte)

        bas = tk.Frame(lateral, bg=MARINE)
        bas.pack(side="bottom", fill="x", padx=px(22), pady=px(22))
        self.label_jeu = tk.Label(bas, text="Aucun jeu", font=f["gras"], bg=MARINE, fg="#FFFFFF",
                                  anchor="w", justify="left", wraplength=px(196))
        self.label_jeu.pack(fill="x")
        self.label_effectif = tk.Label(bas, text="", font=f["petit"], bg=MARINE, fg=TEXTE_LATERAL,
                                       anchor="w", justify="left")
        self.label_effectif.pack(fill="x", pady=(px(2), 0))
        self.label_sauvegarde = tk.Label(bas, text="", font=f["petit"], bg=MARINE, fg=TEXTE_LATERAL,
                                         anchor="w")
        self.label_sauvegarde.pack(fill="x", pady=(px(10), 0))

    def _item_navigation(self, parent, cle, texte):
        px = self.px
        ligne = tk.Frame(parent, bg=MARINE, cursor="hand2")
        ligne.pack(fill="x", pady=1)
        barre = tk.Frame(ligne, bg=MARINE, width=px(4))
        barre.pack(side="left", fill="y")
        etiquette = tk.Label(ligne, text=texte, font=self.f["corps"], bg=MARINE, fg=TEXTE_LATERAL,
                             anchor="w", padx=px(18), pady=px(11))
        etiquette.pack(side="left", fill="x", expand=True)
        badge = tk.Label(ligne, text="", font=self.f["petit_gras"], bg=MARINE, fg=MARINE,
                         padx=px(8), pady=px(1))
        badge.pack(side="right", padx=(0, px(14)))
        for widget in (ligne, etiquette, badge):
            widget.bind("<Button-1>", lambda e, c=cle: self.aller(c))
            widget.bind("<Enter>", lambda e, c=cle: self._survol_navigation(c, True))
            widget.bind("<Leave>", lambda e, c=cle: self._survol_navigation(c, False))
        self.nav[cle] = (ligne, barre, etiquette, badge)

    def _survol_navigation(self, cle, dessus):
        if cle != self.page:
            self._colorer_ligne(cle, MARINE_CLAIR if dessus else MARINE, TEXTE_LATERAL, MARINE)

    def _colorer_ligne(self, cle, fond, texte, barre):
        ligne, bande, etiquette, badge = self.nav[cle]
        ligne.configure(bg=fond)
        bande.configure(bg=barre)
        etiquette.configure(bg=fond, fg=texte)
        if badge.cget("text") == "":
            badge.configure(bg=fond)

    def _colorer_navigation(self):
        for cle, _ in NAVIGATION:
            if cle == self.page:
                self._colorer_ligne(cle, MARINE_CLAIR, "#FFFFFF", AMBRE)
            else:
                self._colorer_ligne(cle, MARINE, TEXTE_LATERAL, MARINE)

    def _construire_entete(self, parent):
        px, f = self.px, self.f
        entete = tk.Frame(parent, bg=FOND)
        entete.grid(row=0, column=0, sticky="ew", padx=px(28), pady=(px(26), px(18)))
        entete.columnconfigure(0, weight=1)

        gauche = tk.Frame(entete, bg=FOND)
        gauche.grid(row=0, column=0, sticky="w")
        self.titre_page = tk.Label(gauche, text="", font=f["titre"], bg=FOND, fg=ENCRE, anchor="w")
        self.titre_page.pack(anchor="w")
        self.sous_titre = tk.Label(gauche, text="", font=f["corps"], bg=FOND, fg=ENCRE_DOUCE,
                                   anchor="w", justify="left", wraplength=px(560))
        self.sous_titre.pack(anchor="w", pady=(px(2), 0))

        cadre, corps = self.carte(entete)
        cadre.grid(row=0, column=1, sticky="e")
        corps.pack_configure(padx=px(16), pady=px(10))
        horloge = tk.Frame(corps, bg=CARTE)
        horloge.pack(side="left", padx=(0, px(18)))
        self.label_horloge = tk.Label(horloge, text="", font=f["horloge"], bg=CARTE, fg=ENCRE)
        self.label_horloge.pack(anchor="w")
        self.label_mode_heure = tk.Label(horloge, text="", font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE)
        self.label_mode_heure.pack(anchor="w")
        saisie = tk.Frame(corps, bg=CARTE)
        saisie.pack(side="left")
        tk.Label(saisie, text="Fixer l'heure", font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE).pack(anchor="w")
        ligne = tk.Frame(saisie, bg=CARTE)
        ligne.pack(pady=(px(3), 0))
        self.entree_heure = ttk.Entry(ligne, width=7, font=f["corps"])
        self.entree_heure.pack(side="left")
        self.entree_heure.bind("<Return>", lambda e: self.appliquer_heure())
        ttk.Button(ligne, text="Maintenant", style="Secondaire.TButton",
                   command=self.heure_reelle).pack(side="left", padx=(px(6), 0))
        self._maj_horloge()

    def _construire_statut(self, parent):
        px = self.px
        tk.Frame(parent, bg=BORD, height=1).grid(row=2, column=0, sticky="ew")
        self.statut = tk.Frame(parent, bg=CARTE)
        self.statut.grid(row=3, column=0, sticky="ew")
        self.pastille = tk.Canvas(self.statut, width=px(14), height=px(14), bg=CARTE,
                                  highlightthickness=0)
        self.rond = self.pastille.create_oval(px(2), px(2), px(12), px(12), fill=ACCENT, outline="")
        self.pastille.pack(side="left", padx=(px(28), px(10)), pady=px(13))
        self.label_statut = tk.Label(self.statut, text="", font=self.f["corps"], bg=CARTE, fg=ENCRE,
                                     anchor="w")
        self.label_statut.pack(side="left", fill="x", expand=True)

    def message(self, texte, erreur=False, info=False):
        # vert = ok, rouge = erreur, neutre = information
        texte = str(texte)
        texte = texte[:1].upper() + texte[1:]
        if erreur:
            fond, encre, pastille = ROUGE_PALE, ROUGE, ROUGE
        elif info:
            fond, encre, pastille = CARTE, ENCRE_DOUCE, ACCENT
        else:
            fond, encre, pastille = VERT_PALE, VERT_FONCE, VERT
        self.statut.configure(bg=fond)
        self.pastille.configure(bg=fond)
        self.pastille.itemconfigure(self.rond, fill=pastille)
        self.label_statut.configure(text=texte, bg=fond, fg=encre)

    def _creer_etat_vide(self, page, cle):
        px = self.px
        vide, corps = self.carte(page)
        vide.grid(row=0, column=0, sticky="nsew")
        corps.pack_forget()
        centre = tk.Frame(vide, bg=CARTE)
        centre.place(relx=0.5, rely=0.45, anchor="center")
        titre = tk.Label(centre, text="", font=self.f["grand"], bg=CARTE, fg=ENCRE)
        titre.pack()
        texte = tk.Label(centre, text="", font=self.f["corps"], bg=CARTE, fg=ENCRE_DOUCE,
                         justify="center", wraplength=px(420))
        texte.pack(pady=(px(6), px(16)))
        ttk.Button(centre, text="Aller à « Préparer »", style="Primaire.TButton",
                   command=lambda: self.aller("preparer")).pack()
        self.vides[cle] = vide
        self.textes_vides[cle] = (titre, texte)

    # ---------- Navigation et rafraîchissement ----------

    def rotation_prete(self):
        return self.jeu is not None and self.jeu.a_une_rotation()

    def aller(self, cle):
        self.page = cle
        self.pages[cle].tkraise()
        titre, sous_titre = TITRES[cle]
        self.titre_page.configure(text=titre)
        self.sous_titre.configure(text=sous_titre)
        self._colorer_navigation()
        self.rafraichir_page()

    def rafraichir_page(self):
        cle = self.page
        self.maj_lateral()
        if cle in self.vides:
            if self.rotation_prete():
                self.vides[cle].grid_remove()
                self.contenus[cle].grid()
            else:
                titre, texte = self.textes_vides[cle]
                if self.jeu is None:
                    titre.configure(text="Aucun jeu pour l'instant")
                    texte.configure(text="Crée un jeu ou charge l'exemple pour commencer.")
                else:
                    titre.configure(text="La rotation n'est pas encore calculée")
                    texte.configure(text="Ajoute au moins une équipe et un poste, "
                                         "puis calcule la rotation.")
                self.contenus[cle].grid_remove()
                self.vides[cle].grid()
                return
        {"preparer": self.maj_preparer, "planning": self.dessiner_planning,
         "suivi": self.maj_suivi, "scores": self.maj_scores,
         "classement": self.maj_classement, "imprevu": self.maj_imprevu}[cle]()

    def maj_lateral(self):
        jeu = self.jeu
        if jeu is None:
            self.label_jeu.configure(text="Aucun jeu")
            self.label_effectif.configure(text="")
        else:
            fermes = len([p for p in jeu.postes if not p.ouvert])
            postes = f"{len(jeu.postes)} postes" + (f" ({fermes} fermé(s))" if fermes else "")
            self.label_jeu.configure(text=jeu.nom)
            self.label_effectif.configure(text=f"{len(jeu.equipes)} équipes\n{postes}")
        self.maj_badges()

    def maj_badges(self):
        badge = self.nav["scores"][3]
        n = 0
        if self.rotation_prete():
            maintenant, _ = self.heure_affichage()
            n = len(self.jeu.passages_a_noter(maintenant))
        if n > 0:
            badge.configure(text=str(n), bg=AMBRE, fg=MARINE)
        else:
            fond = MARINE_CLAIR if self.page == "scores" else MARINE
            badge.configure(text="", bg=fond)

    def _tick(self):
        self.secondes += 1
        self._maj_horloge()
        if self.secondes % INTERVALLE_SUIVI_S == 0:
            self.maj_badges()
            if self.page in ("suivi", "planning") and self.rotation_prete():
                self.rafraichir_page()  # sans clic de Fennec (EF-03.4)
        self.fenetre.after(1000, self._tick)

    def _molette(self, evenement):
        if evenement.num == 4:
            pas = -2
        elif evenement.num == 5:
            pas = 2
        else:
            pas = -2 if evenement.delta > 0 else 2
        try:
            widget = self.fenetre.winfo_containing(evenement.x_root, evenement.y_root)
        except (KeyError, tk.TclError):
            return
        while widget is not None:
            if isinstance(widget, ZoneDefilante):
                widget.defiler(pas)
                return
            if widget is getattr(self, "canvas_planning", None):
                widget.yview_scroll(pas, "units")
                return
            widget = widget.master

    # ---------- L'heure ----------

    def heure_choisie(self):
        # Pour les actions : une heure mal écrite est une erreur
        return lire_heure(self.entree_heure.get(), heure_actuelle())

    def heure_affichage(self):
        # Pour les affichages : si l'heure est mal écrite, on prend l'heure réelle
        try:
            return self.heure_choisie(), True
        except ErreurJeu:
            return heure_actuelle(), False

    def _maj_horloge(self):
        maintenant, valide = self.heure_affichage()
        if not valide:
            self.label_horloge.configure(text="--h--", fg=ROUGE)
            self.label_mode_heure.configure(text="heure incomprise", fg=ROUGE)
        elif self.entree_heure.get().strip() == "":
            self.label_horloge.configure(text=f"{maintenant:%Hh%M}", fg=ENCRE)
            self.label_mode_heure.configure(text="heure de l'ordinateur", fg=ENCRE_DOUCE)
        else:
            self.label_horloge.configure(text=f"{maintenant:%Hh%M}", fg=AMBRE_FONCE)
            self.label_mode_heure.configure(text="heure fixée", fg=AMBRE_FONCE)

    def appliquer_heure(self):
        self._maj_horloge()
        try:
            self.heure_choisie()
        except ErreurJeu as erreur:
            self.message(erreur, True)
            return
        if self.rotation_prete():
            self.rafraichir_page()

    def heure_reelle(self):
        self.entree_heure.delete(0, tk.END)
        self.appliquer_heure()

    # ---------- Sauvegarde ----------

    def sauvegarder_jeu(self):
        # Après chaque changement : le jeu survit à un arrêt brutal de l'ordinateur (ENF-04)
        try:
            sauvegarder(self.jeu)
            self.label_sauvegarde.configure(text=f"Sauvegardé à {heure_actuelle():%Hh%M}")
        except OSError as erreur:
            self.label_sauvegarde.configure(text="Non sauvegardé")
            self.message(f"le jeu n'a pas pu être sauvegardé ({erreur.strerror}).", True)

    def confirmer_remplacement(self):
        # Remplacer un jeu qui a des scores les ferait perdre : on demande d'abord
        if self.jeu is None or self.jeu.nombre_scores() == 0:
            return True
        return messagebox.askyesno("Remplacer le jeu ?",
                                   f"Le jeu « {self.jeu.nom} » a {self.jeu.nombre_scores()} "
                                   "score(s) encodé(s). Le remplacer les efface. Continuer ?")

    # ================= Page « Préparer » =================

    def _page_preparer(self, page):
        px, f = self.px, self.f
        page.columnconfigure(0, weight=1, uniform="prep")
        page.columnconfigure(1, weight=1, uniform="prep")
        page.rowconfigure(0, weight=0)
        page.rowconfigure(1, weight=1)

        cadre, corps = self.carte(page, "Le jeu")
        cadre.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, px(16)))
        corps.columnconfigure(0, weight=1)
        self.entree_nom = self._champ(corps, 0, "Nom du jeu", None, "ex. La malédiction du capitaine Barbe-Grise")
        self.entree_debut = self._champ(corps, 1, "Début", 8, "ex. 14h00")
        self.entree_fin = self._champ(corps, 2, "Fin", 8, "vide = 17h30")
        self.entree_fin.insert(0, "17h30")
        boutons = tk.Frame(corps, bg=CARTE)
        boutons.grid(row=1, column=3, sticky="e", pady=(px(4), 0))
        ttk.Button(boutons, text="Créer le jeu", style="Primaire.TButton",
                   command=self.creer_jeu).pack(side="left")
        ttk.Button(boutons, text="Charger l'exemple", style="Secondaire.TButton",
                   command=self.charger_exemple).pack(side="left", padx=(px(8), 0))

        self.entree_equipe, self.liste_equipes, self.cadre_equipes = self._carte_liste(
            page, 0, "Équipes", self.ajouter_equipe)
        self.entree_poste, self.liste_postes, self.cadre_postes = self._carte_liste(
            page, 1, "Postes", self.ajouter_poste)

        cadre, corps = self.carte(page)
        cadre.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(px(16), 0))
        self.texte_rotation = tk.Label(corps, text="", font=f["corps"], bg=CARTE, fg=ENCRE_DOUCE,
                                       anchor="w", justify="left", wraplength=px(640))
        self.texte_rotation.pack(side="left", fill="x", expand=True)
        ttk.Button(corps, text="Calculer la rotation", style="Primaire.TButton",
                   command=self.calculer_rotation).pack(side="right")

    def _champ(self, parent, colonne, libelle, largeur, aide):
        px, f = self.px, self.f
        tk.Label(parent, text=libelle, font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE,
                 anchor="w").grid(row=0, column=colonne, sticky="w", padx=(0, px(12)))
        entree = ttk.Entry(parent, font=f["corps"], width=largeur or 20)
        entree.grid(row=1, column=colonne, sticky="ew", padx=(0, px(12)), pady=(px(4), 0))
        tk.Label(parent, text=aide, font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE,
                 anchor="w").grid(row=2, column=colonne, sticky="w", padx=(0, px(12)), pady=(px(3), 0))
        return entree

    def _carte_liste(self, page, colonne, titre, commande):
        px = self.px
        cadre, corps = self.carte(page, titre)
        cadre.grid(row=1, column=colonne, sticky="nsew",
                   padx=(0, px(8)) if colonne == 0 else (px(8), 0))
        saisie = tk.Frame(corps, bg=CARTE)
        saisie.pack(fill="x")
        saisie.columnconfigure(0, weight=1)
        entree = ttk.Entry(saisie, font=self.f["corps"])
        entree.grid(row=0, column=0, sticky="ew")
        entree.bind("<Return>", lambda e: commande())
        ttk.Button(saisie, text="Ajouter", style="Secondaire.TButton",
                   command=commande).grid(row=0, column=1, padx=(px(8), 0))
        liste = ttk.Treeview(corps, style="Liste.Treeview", show="tree", selectmode="none",
                             columns=("etat",), height=6)
        liste.column("#0", stretch=True)
        liste.column("etat", width=px(90), anchor="e", stretch=False)
        liste.tag_configure("vide", foreground=ENCRE_DOUCE)
        liste.tag_configure("ferme", foreground=ROUGE)
        liste.pack(fill="both", expand=True, pady=(px(12), 0))
        return entree, liste, cadre

    @staticmethod
    def _remplir_liste(liste, lignes, texte_vide):
        liste.delete(*liste.get_children())
        if not lignes:
            liste.insert("", "end", text=texte_vide, tags=("vide",))
        for texte, etat, tag in lignes:
            liste.insert("", "end", text=texte, values=(etat,), tags=(tag,))

    def maj_preparer(self):
        jeu = self.jeu
        equipes = [(e.nom, "", "") for e in jeu.equipes] if jeu else []
        postes = ([(p.nom, "" if p.ouvert else "Fermé", "" if p.ouvert else "ferme")
                   for p in jeu.postes] if jeu else [])
        self._remplir_liste(self.liste_equipes, equipes, "Aucune équipe pour l'instant")
        self._remplir_liste(self.liste_postes, postes, "Aucun poste pour l'instant")
        self.cadre_equipes.compte.configure(text=str(len(equipes)) if equipes else "")
        self.cadre_postes.compte.configure(text=str(len(postes)) if postes else "")
        if jeu is None:
            texte = "Crée un jeu ou charge l'exemple pour commencer."
        elif jeu.a_une_rotation():
            texte = (f"Rotation prête : {len(jeu.equipes)} équipes, {len(jeu.creneaux)} créneaux, "
                     f"de {jeu.creneaux[0].debut:%Hh%M} à {jeu.creneaux[-1].fin:%Hh%M}. "
                     "Elle est visible dans « Planning ».")
        else:
            texte = ("Ajoute les équipes et les postes, puis calcule la rotation. "
                     "Il faut au maximum une équipe de plus que de postes.")
        self.texte_rotation.configure(text=texte)

    # ---------- Actions de la page « Préparer » ----------

    def creer_jeu(self):
        try:
            debut = lire_heure(self.entree_debut.get(), None)
            if debut is None:
                raise ErreurJeu("il faut une heure de début.")
            fin = lire_heure(self.entree_fin.get(), FIN_PAR_DEFAUT)
            nouveau = GrandJeu(self.entree_nom.get(), debut, fin)
            if not self.confirmer_remplacement():
                self.message("Jeu en cours gardé.", info=True)
                return
            self.jeu = nouveau
            self.vider_scores()
            self.message(f"Jeu « {self.jeu.nom} » créé. Ajoute les équipes et les postes.")
            self.sauvegarder_jeu()
            self.rafraichir_page()
        except ErreurJeu as erreur:
            self.message(erreur, True)

    def charger_exemple(self):
        if not self.confirmer_remplacement():
            self.message("Jeu en cours gardé.", info=True)
            return
        self.jeu = jeu_exemple()
        self.vider_scores()
        self.message("Exemple chargé (7 équipes, 6 postes). Clique sur « Calculer la rotation ».")
        self.sauvegarder_jeu()
        self.rafraichir_page()

    def ajouter_equipe(self):
        self._ajouter(self.entree_equipe, "ajouter_equipe", "Équipe ajoutée.")

    def ajouter_poste(self):
        self._ajouter(self.entree_poste, "ajouter_poste", "Poste ajouté.")

    def _ajouter(self, entree, methode, texte):
        if self.jeu is None:
            self.message("crée d'abord le jeu.", True)
            return
        try:
            avait_rotation = self.jeu.a_une_rotation()
            getattr(self.jeu, methode)(entree.get())  # efface la rotation (voir domaine.py)
            entree.delete(0, tk.END)
            if avait_rotation:
                self.vider_scores()
                self.message(texte + " La rotation a été effacée : recalcule-la.")
            else:
                self.message(texte)
            self.sauvegarder_jeu()
            self.rafraichir_page()
        except ErreurJeu as erreur:
            self.message(erreur, True)

    def calculer_rotation(self):
        if self.jeu is None:
            self.message("crée d'abord le jeu.", True)
            return
        nb_scores = self.jeu.nombre_scores()
        if nb_scores > 0:
            # Recalculer la rotation remplace tous les passages, donc tous les scores
            if not messagebox.askyesno("Recalculer la rotation ?",
                                       f"{nb_scores} score(s) déjà encodé(s). Recalculer la "
                                       "rotation les efface. Continuer ?"):
                self.message("Rotation inchangée.", info=True)
                return
        try:
            self.jeu.calculer_rotation()
        except ErreurJeu as erreur:
            self.message(erreur, True)
            return
        self.vider_scores()  # les lignes affichées concernaient l'ancienne rotation
        self.message(f"Rotation prête : {len(self.jeu.equipes)} équipes, "
                     f"{len(self.jeu.creneaux)} créneaux.")
        self.sauvegarder_jeu()
        self.aller("planning")

    # ================= Page « Planning » =================

    def _page_planning(self, page):
        px = self.px
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        barre = tk.Frame(page, bg=FOND)
        barre.grid(row=0, column=0, sticky="ew", pady=(0, px(14)))
        self.bouton_vue = {}
        for cle, texte in (("equipes", "Par équipe"), ("postes", "Par poste")):
            bouton = ttk.Button(barre, text=texte, command=lambda c=cle: self.choisir_vue(c))
            bouton.pack(side="left", padx=(0, px(6)))
            self.bouton_vue[cle] = bouton
        ttk.Button(barre, text="Enregistrer le planning", style="Secondaire.TButton",
                   command=self.enregistrer_planning).pack(side="right")

        cadre = tk.Frame(page, bg=CARTE, highlightbackground=BORD, highlightthickness=1)
        cadre.grid(row=1, column=0, sticky="nsew")
        cadre.columnconfigure(0, weight=1)
        cadre.rowconfigure(0, weight=1)
        self.canvas_planning = tk.Canvas(cadre, bg=CARTE, highlightthickness=0, bd=0,
                                         yscrollincrement=px(24))
        vertical = ttk.Scrollbar(cadre, orient="vertical", command=self.canvas_planning.yview)
        horizontal = ttk.Scrollbar(cadre, orient="horizontal", command=self.canvas_planning.xview)
        self.canvas_planning.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.canvas_planning.grid(row=0, column=0, sticky="nsew")
        self.canvas_planning.bind("<Configure>", lambda e: self.dessiner_planning()
                                  if self.page == "planning" and self.rotation_prete() else None)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self._colorer_vues()

    def _colorer_vues(self):
        for cle, bouton in self.bouton_vue.items():
            bouton.configure(style="SegmentActif.TButton" if cle == self.vue_planning
                             else "Segment.TButton")

    def choisir_vue(self, cle):
        self.vue_planning = cle
        self._colorer_vues()
        if self.page == "planning":
            self.rafraichir_page()

    def dessiner_planning(self):
        px, f = self.px, self.f
        c, jeu = self.canvas_planning, self.jeu
        c.delete("all")
        self._colorer_vues()
        maintenant, _ = self.heure_affichage()
        actuel = jeu.creneau_a(maintenant)
        n = len(jeu.creneaux)
        x0, largeur_nom, gap = px(20), px(150), px(6)
        h_entete, ch = px(64), px(54)
        libre = c.winfo_width() - x0 - largeur_nom - px(40)  # place pour les colonnes
        cw = max(px(104), min(px(150), libre // n - gap))
        colonne_x = lambda k: x0 + largeur_nom + k * (cw + gap)

        if self.vue_planning == "equipes":
            totaux = {ligne.equipe: ligne.total for ligne in jeu.classement()}
            lignes = []
            for equipe in jeu.equipes:
                cellules = []
                for passage in jeu.passages_de(equipe):
                    fond, encre = self.couleur_poste(passage.poste)
                    titre = "Attente QG" if passage.poste.attente else passage.poste.nom
                    details = []
                    if passage.score is not None:
                        details.append(points(passage.score))
                    if not passage.poste.ouvert:
                        details.append("fermé")
                    cellules.append((titre, ", ".join(details), fond, encre))
                lignes.append((equipe.nom, points(totaux.get(equipe, 0)), ENCRE_DOUCE, cellules))
        else:
            lignes = []
            for poste in jeu.positions:
                cellules = []
                for creneau in jeu.creneaux:
                    equipes = jeu.equipes_au_poste(poste, creneau)
                    if equipes:
                        fond, encre = self.couleur_poste(poste)
                        cellules.append((", ".join(e.nom for e in equipes), "", fond, encre))
                    else:
                        cellules.append(("libre", "", FOND, ENCRE_DOUCE))
                nom = "Attente (QG)" if poste.attente else poste.nom
                sous = "" if poste.ouvert else "fermé"
                lignes.append((nom, sous, ROUGE, cellules))

        total_h = h_entete + len(lignes) * (ch + gap) + px(20)
        total_l = colonne_x(n) + px(20)

        for k, creneau in enumerate(jeu.creneaux):
            x = colonne_x(k)
            en_cours = creneau is actuel
            if en_cours:
                rect_arrondi(c, x - px(5), px(6), x + cw + px(5), total_h - px(8), px(10),
                             fill=AMBRE_PALE)
            passe = maintenant >= creneau.fin
            couleur = AMBRE_FONCE if en_cours else (ENCRE_DOUCE if passe else ENCRE)
            c.create_text(x + cw // 2, px(22), text=f"{creneau.debut:%Hh%M}",
                          font=f["grand"], fill=couleur)
            c.create_text(x + cw // 2, px(44), text="en cours" if en_cours else f"jusqu'à {creneau.fin:%Hh%M}",
                          font=f["petit_gras"] if en_cours else f["petit"],
                          fill=AMBRE_FONCE if en_cours else ENCRE_DOUCE)

        for i, (nom, sous, couleur_sous, cellules) in enumerate(lignes):
            y = h_entete + i * (ch + gap)
            milieu = y + ch // 2
            c.create_text(x0, milieu - (px(8) if sous else 0), text=nom, font=f["gras"],
                          fill=ENCRE, anchor="w")
            if sous:
                c.create_text(x0, milieu + px(10), text=sous, font=f["petit"],
                              fill=couleur_sous, anchor="w")
            for k, (titre, details, fond, encre) in enumerate(cellules):
                x = colonne_x(k)
                rect_arrondi(c, x, y, x + cw, y + ch, px(8), fill=fond)
                if details:
                    c.create_text(x + cw // 2, milieu - px(8), text=titre, font=f["gras"],
                                  fill=encre, width=cw - px(12), justify="center")
                    c.create_text(x + cw // 2, milieu + px(11), text=details, font=f["petit"],
                                  fill=encre, width=cw - px(12), justify="center")
                else:
                    c.create_text(x + cw // 2, milieu, text=titre, font=f["gras"],
                                  fill=encre, width=cw - px(12), justify="center")
        c.configure(scrollregion=(0, 0, total_l, total_h))

    def enregistrer_planning(self):
        # On choisit où enregistrer le fichier texte, prêt à imprimer (EF-02.3)
        if not self.rotation_prete():
            self.message("il faut d'abord créer le jeu et calculer la rotation.", True)
            return
        chemin = filedialog.asksaveasfilename(title="Enregistrer le planning",
                                              initialfile="planning.txt",
                                              defaultextension=".txt",
                                              filetypes=[("Fichier texte", "*.txt")])
        if not chemin:
            return  # on a cliqué sur Annuler
        try:
            ecrire_planning(self.jeu, chemin)
            self.message(f"Planning enregistré dans {chemin}, prêt à imprimer.")
        except OSError as erreur:
            self.message(f"impossible d'enregistrer le planning ({erreur.strerror}).", True)

    # ================= Page « Suivi en direct » =================

    def _page_suivi(self, page):
        px = self.px
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        cadre, corps = self.carte(page)
        cadre.grid(row=0, column=0, sticky="ew", pady=(0, px(12)))
        corps.pack_configure(padx=px(20), pady=px(12))
        self.canvas_progression = tk.Canvas(corps, height=px(118), bg=CARTE, highlightthickness=0)
        self.canvas_progression.pack(fill="x")
        self.canvas_progression.bind("<Configure>", lambda e: self.dessiner_progression())
        self.zone_suivi = ZoneDefilante(page, FOND, self.px(24))
        self.zone_suivi.grid(row=1, column=0, sticky="nsew")
        self.zone_suivi.canvas.bind("<Configure>", self.placer_cartes_suivi, add="+")
        self.cartes_suivi = []

    def dessiner_progression(self):
        if not self.rotation_prete() or self.heure_suivi is None:
            return
        px, f = self.px, self.f
        c, jeu, m = self.canvas_progression, self.jeu, self.heure_suivi
        c.delete("all")
        largeur = max(c.winfo_width(), px(600))
        creneaux = jeu.creneaux
        n = len(creneaux)
        actuel = jeu.creneau_a(m)
        if actuel is not None:
            reste = int((actuel.fin - m).total_seconds() // 60)
            titre = f"Créneau {creneaux.index(actuel) + 1} sur {n}"
            sous = f"{actuel}, encore {reste} min"
        elif m < creneaux[0].debut:
            titre, sous = "Le jeu n'a pas commencé", f"Premier créneau à {creneaux[0].debut:%Hh%M}"
        else:
            titre, sous = "Jeu terminé", f"Dernier créneau fini à {creneaux[-1].fin:%Hh%M}"
        c.create_text(px(2), px(4), text=titre, font=f["titre"], fill=ENCRE, anchor="nw")
        c.create_text(px(2), px(40), text=sous, font=f["corps"], fill=ENCRE_DOUCE, anchor="nw")

        # Légende des pastilles des équipes, alignée à droite
        x = largeur - px(4)
        for fond, texte in ((AMBRE, "En cours"), (ROUGE_PALE, "Score manquant"), (ACCENT_PALE, "Score noté")):
            police = f["petit"]
            largeur_texte = tkfont.Font(font=police).measure(texte)
            c.create_text(x, px(14), text=texte, font=police, fill=ENCRE_DOUCE, anchor="e")
            x -= largeur_texte + px(8)
            rect_arrondi(c, x - px(12), px(8), x, px(20), px(3), fill=fond)
            x -= px(26)

        gap = px(6)
        bas = px(74)
        largeur_segment = (largeur - px(4) - gap * (n - 1)) / n
        for k, creneau in enumerate(creneaux):
            x1 = px(2) + k * (largeur_segment + gap)
            x2 = x1 + largeur_segment
            rect_arrondi(c, x1, bas, x2, bas + px(10), px(4), fill=GRIS_PALE)
            if m >= creneau.fin:
                rect_arrondi(c, x1, bas, x2, bas + px(10), px(4), fill=ACCENT)
            elif creneau.contient(m):
                part = (m - creneau.debut).total_seconds() / (creneau.fin - creneau.debut).total_seconds()
                rect_arrondi(c, x1, bas, x1 + max(px(8), largeur_segment * part), bas + px(10),
                             px(4), fill=AMBRE)
            c.create_text(x1, bas + px(16), text=f"{creneau.debut:%Hh%M}", font=f["petit"],
                          fill=ENCRE_DOUCE, anchor="nw")

    def maj_suivi(self):
        m, _ = self.heure_affichage()
        self.heure_suivi = m
        self.dessiner_progression()
        zone = self.zone_suivi
        position = zone.canvas.yview()[0]  # on garde l'endroit où on a fait défiler
        for widget in zone.interieur.winfo_children():
            widget.destroy()
        self.cartes_suivi = [self.carte_equipe(zone.interieur, equipe, m) for equipe in self.jeu.equipes]
        self.placer_cartes_suivi()
        self.fenetre.update_idletasks()
        zone.canvas.yview_moveto(position)

    def placer_cartes_suivi(self, evenement=None):
        px = self.px
        zone = self.zone_suivi
        colonnes = max(1, zone.canvas.winfo_width() // px(320))
        for i in range(8):
            zone.interieur.columnconfigure(i, weight=1 if i < colonnes else 0,
                                           uniform="suivi" if i < colonnes else "")
        for i, carte in enumerate(self.cartes_suivi):
            carte.grid_forget()
            carte.grid(row=i // colonnes, column=i % colonnes, sticky="nsew",
                       padx=px(6), pady=px(6))

    def carte_equipe(self, parent, equipe, m):
        px, f, jeu = self.px, self.f, self.jeu
        cadre, corps = self.carte(parent)
        actuel = jeu.passage_actuel(equipe, m)
        suivant = jeu.passage_suivant(equipe, m)
        tk.Label(corps, text=equipe.nom, font=f["grand"], bg=CARTE, fg=ENCRE, anchor="w").pack(fill="x")

        tk.Label(corps, text="Maintenant", font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE,
                 anchor="w").pack(fill="x", pady=(px(12), px(4)))
        if actuel is None:
            tk.Label(corps, text="Pas d'épreuve en cours", font=f["corps"], bg=CARTE,
                     fg=ENCRE_DOUCE, anchor="w").pack(fill="x")
        else:
            self.pastille_poste(corps, actuel.poste).pack(anchor="w")

        tk.Label(corps, text="Ensuite", font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE,
                 anchor="w").pack(fill="x", pady=(px(12), px(2)))
        if suivant is None:
            ensuite = "Plus rien"
        else:
            poste = "le QG" if suivant.poste.attente else suivant.poste.nom
            ensuite = f"{poste} à {suivant.creneau.debut:%Hh%M}"
        tk.Label(corps, text=ensuite, font=f["gras"], bg=CARTE, fg=ENCRE, anchor="w").pack(fill="x")

        passages = jeu.passages_de(equipe)
        taille = max(px(16), min(px(30), px(250) // max(len(passages), 1) - px(4)))
        pastilles = tk.Canvas(corps, width=len(passages) * (taille + px(4)), height=taille + 2,
                              bg=CARTE, highlightthickness=0)
        pastilles.pack(anchor="w", pady=(px(14), 0))
        for k, passage in enumerate(passages):
            x = k * (taille + px(4))
            etat = passage.etat(m)
            if passage.poste.attente:
                fond, encre, texte, bord = GRIS_PALE, ENCRE_DOUCE, "QG", ""
            elif etat is EtatPassage.EN_COURS:
                fond, encre, bord = AMBRE, MARINE, ""
                texte = "" if passage.score is None else str(passage.score)
            elif etat is EtatPassage.JOUE:
                if passage.score is None:
                    fond, encre, texte, bord = ROUGE_PALE, ROUGE, "?", ""
                else:
                    fond, encre, texte, bord = ACCENT_PALE, ACCENT_FONCE, str(passage.score), ""
            else:
                fond, encre, texte, bord = CARTE, ENCRE_DOUCE, "", BORD
            rect_arrondi(pastilles, x, 1, x + taille, taille + 1, px(5), fill=fond,
                         outline=bord, width=1 if bord else 0)
            if texte:
                pastilles.create_text(x + taille // 2, taille // 2 + 1, text=texte,
                                      font=f["petit_gras"], fill=encre)
        return cadre

    # ================= Page « Scores » =================

    def _page_scores(self, page):
        px, f = self.px, self.f
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        cadre, corps = self.carte(page)
        cadre.grid(row=0, column=0, sticky="ew", pady=(0, px(12)))
        corps.pack_configure(padx=px(16), pady=px(12))
        ttk.Button(corps, text="◀", style="Secondaire.TButton", width=3,
                   command=self.creneau_precedent).pack(side="left")
        bloc = tk.Frame(corps, bg=CARTE)
        bloc.pack(side="left", padx=px(16))
        self.label_creneau = tk.Label(bloc, text="", font=f["grand"], bg=CARTE, fg=ENCRE)
        self.label_creneau.pack(anchor="w")
        self.label_horaire = tk.Label(bloc, text="", font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE)
        self.label_horaire.pack(anchor="w")
        ttk.Button(corps, text="▶", style="Secondaire.TButton", width=3,
                   command=self.creneau_suivant).pack(side="left")
        ttk.Button(corps, text="Créneau en cours", style="Secondaire.TButton",
                   command=self.ouvrir_scores).pack(side="left", padx=(px(16), 0))
        tk.Label(corps, text="Score de 0 à 10, puis Entrée ou « Enregistrer »", font=f["petit"],
                 bg=CARTE, fg=ENCRE_DOUCE).pack(side="right")

        self.zone_scores = ZoneDefilante(page, FOND, px(24))
        self.zone_scores.grid(row=1, column=0, sticky="nsew")
        self.zone_scores.interieur.columnconfigure(0, weight=1)
        self.controle_score = self.fenetre.register(
            lambda texte: texte == "" or (texte.isdigit() and len(texte) <= 2))

    def vider_scores(self):
        # Nouveau jeu ou nouvelle rotation : les lignes affichées ne sont plus valables
        self.numero_creneau = 0
        self.positionner_scores = True

    def maj_scores(self):
        jeu = self.jeu
        maintenant, _ = self.heure_affichage()
        if self.positionner_scores:
            creneau = jeu.creneau_a(maintenant)
            if creneau is not None:
                self.numero_creneau = jeu.creneaux.index(creneau)
            elif maintenant >= jeu.creneaux[-1].fin:
                self.numero_creneau = len(jeu.creneaux) - 1  # jeu fini : les derniers scores à encoder
            else:
                self.numero_creneau = 0  # jeu pas encore commencé
            self.positionner_scores = False
        self.numero_creneau = min(self.numero_creneau, len(jeu.creneaux) - 1)
        self.afficher_creneau(maintenant)

    def afficher_creneau(self, maintenant):
        # Une ligne par équipe du créneau : équipe, poste, case du score
        px, f, jeu = self.px, self.f, self.jeu
        zone = self.zone_scores
        for widget in zone.interieur.winfo_children():
            widget.destroy()
        creneau = jeu.creneaux[self.numero_creneau]
        self.label_creneau.configure(text=f"Créneau {self.numero_creneau + 1} sur {len(jeu.creneaux)}")
        self.label_horaire.configure(text=str(creneau))
        for rang, equipe in enumerate(jeu.equipes):
            passage = jeu.passage_de(equipe, creneau)
            cadre, corps = self.carte(zone.interieur)
            cadre.grid(row=rang, column=0, sticky="ew", pady=px(4))
            corps.pack_configure(padx=px(20), pady=px(10))
            for colonne, largeur in enumerate((190, 200, 110, 80, 130)):
                corps.columnconfigure(colonne, minsize=px(largeur))
            corps.columnconfigure(5, weight=1)
            tk.Label(corps, text=equipe.nom, font=f["grand"], bg=CARTE, fg=ENCRE,
                     anchor="w").grid(row=0, column=0, sticky="w")
            self.pastille_poste(corps, passage.poste).grid(row=0, column=1, sticky="w")
            if passage.poste.attente:
                tk.Label(corps, text="Pas de points au QG", font=f["corps"], bg=CARTE,
                         fg=ENCRE_DOUCE).grid(row=0, column=2, columnspan=4, sticky="w")
                continue
            peut = passage.peut_recevoir_score(maintenant)
            etat = passage.etat(maintenant)
            tk.Label(corps, text=etat.value.capitalize(), font=f["corps"], bg=CARTE,
                     fg=AMBRE_FONCE if etat is EtatPassage.EN_COURS else ENCRE_DOUCE,
                     anchor="w").grid(row=0, column=2, sticky="w")
            entree = ttk.Entry(corps, width=4, justify="center", font=f["score"], validate="key",
                               validatecommand=(self.controle_score, "%P"))
            entree.grid(row=0, column=3, sticky="w", padx=(0, px(8)))
            if passage.score is not None:
                entree.insert(0, str(passage.score))
            retour = tk.Label(corps, text="", font=f["petit_gras"], bg=CARTE, fg=VERT_FONCE, anchor="w")
            bouton = ttk.Button(corps, text="Corriger" if passage.score is not None else "Enregistrer",
                                style="Secondaire.TButton" if passage.score is not None else "Primaire.TButton")
            bouton.configure(command=lambda p=passage, e=entree, b=bouton, r=retour: self.valider_score(p, e, b, r))
            bouton.grid(row=0, column=4, sticky="w", padx=(0, px(12)))
            retour.grid(row=0, column=5, sticky="w")
            if passage.score is not None:
                retour.configure(text="✓ Enregistré")
            if not peut:
                entree.state(["disabled"])
                bouton.state(["disabled"])
                retour.configure(text=f"Commence à {creneau.debut:%Hh%M}", fg=ENCRE_DOUCE)
            else:
                # Entrée dans la case = clic sur le bouton
                entree.bind("<Return>", lambda e, b=bouton: b.invoke())

    def ouvrir_scores(self):
        self.positionner_scores = True
        self.rafraichir_page()

    def creneau_precedent(self):
        if self.rotation_prete() and self.numero_creneau > 0:
            self.numero_creneau -= 1
            self.rafraichir_page()

    def creneau_suivant(self):
        if self.rotation_prete() and self.numero_creneau < len(self.jeu.creneaux) - 1:
            self.numero_creneau += 1
            self.rafraichir_page()

    def valider_score(self, passage, entree, bouton, retour):
        try:
            maintenant = self.heure_choisie()
            try:
                valeur = int(entree.get().strip())
            except ValueError:
                raise ErreurJeu("le score doit être un nombre entier de 0 à 10.")
            if passage.score is None:
                self.jeu.encoder_score(passage.equipe, passage.creneau, valeur, maintenant)
                self.message(f"Score de {passage.equipe.nom} enregistré.")
            elif passage.score != valeur:
                self.jeu.corriger_score(passage.equipe, passage.creneau, valeur)
                self.message(f"Score de {passage.equipe.nom} corrigé.")
            else:
                self.message(f"Score de {passage.equipe.nom} inchangé ({valeur}).", info=True)
                return
            self.sauvegarder_jeu()
            retour.configure(text="✓ Enregistré", fg=VERT_FONCE)
            bouton.configure(text="Corriger", style="Secondaire.TButton")
            self.maj_badges()
        except ErreurJeu as erreur:
            retour.configure(text="Pas enregistré", fg=ROUGE)  # la case ne correspond plus au score gardé
            self.message(erreur, True)

    # ================= Page « Classement » =================

    def _page_classement(self, page):
        px, f = self.px, self.f
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        self.label_avancement = tk.Label(page, text="", font=f["gras"], bg=FOND, fg=ENCRE_DOUCE,
                                         anchor="w")
        self.label_avancement.grid(row=0, column=0, sticky="w", pady=(0, px(12)))
        cadre = tk.Frame(page, bg=CARTE, highlightbackground=BORD, highlightthickness=1)
        cadre.grid(row=1, column=0, sticky="nsew")
        cadre.columnconfigure(0, weight=1)
        cadre.rowconfigure(0, weight=1)
        self.zone_classement = ZoneDefilante(cadre, CARTE, px(24))
        self.zone_classement.grid(row=0, column=0, sticky="nsew")

    def maj_classement(self):
        px, f, jeu = self.px, self.f, self.jeu
        zone = self.zone_classement
        for widget in zone.interieur.winfo_children():
            widget.destroy()
        possibles = len([p for p in jeu.passages if not p.poste.attente])
        self.label_avancement.configure(
            text=f"{jeu.nombre_scores()} scores encodés sur {possibles} épreuves.")
        lignes = jeu.classement()
        maxi = max([ligne.total for ligne in lignes] + [1])
        for i, ligne in enumerate(lignes):
            rangee = tk.Frame(zone.interieur, bg=CARTE)
            rangee.pack(fill="x", padx=px(24), pady=px(10))
            badge = tk.Canvas(rangee, width=px(40), height=px(40), bg=CARTE, highlightthickness=0)
            badge.create_oval(px(2), px(2), px(38), px(38), fill=MEDAILLES.get(ligne.rang, GRIS_PALE) if ligne.total > 0 else GRIS_PALE, outline="")
            badge.create_text(px(20), px(20), text=str(ligne.rang), font=f["grand"], fill=ENCRE)
            badge.pack(side="left")
            tk.Label(rangee, text=ligne.equipe.nom, font=f["grand"], bg=CARTE, fg=ENCRE,
                     width=14, anchor="w").pack(side="left", padx=(px(14), 0))
            tk.Label(rangee, text=points(ligne.total), font=f["grand"], bg=CARTE, fg=ENCRE,
                     width=7, anchor="e").pack(side="right")
            barre = tk.Canvas(rangee, height=px(14), bg=CARTE, highlightthickness=0)
            barre.pack(side="left", fill="x", expand=True, padx=px(16))
            barre.bind("<Configure>", lambda e, b=barre, t=ligne.total, m=maxi: self._tracer_barre(b, t, m))
            if i < len(lignes) - 1:
                tk.Frame(zone.interieur, bg=GRIS_PALE, height=1).pack(fill="x", padx=px(24))
        tk.Label(zone.interieur, text="Les équipes à égalité partagent le même rang.",
                 font=f["petit"], bg=CARTE, fg=ENCRE_DOUCE, anchor="w").pack(
                     fill="x", padx=px(24), pady=(px(14), px(16)))

    def _tracer_barre(self, canvas, total, maxi):
        px = self.px
        canvas.delete("all")
        largeur, hauteur = canvas.winfo_width(), canvas.winfo_height()
        rect_arrondi(canvas, 0, 0, largeur, hauteur, px(6), fill=GRIS_PALE)
        if total > 0:
            rect_arrondi(canvas, 0, 0, max(px(14), largeur * total / maxi), hauteur, px(6), fill=ACCENT)

    # ================= Page « Imprévu » =================

    def _page_imprevu(self, page):
        px, f = self.px, self.f
        page.columnconfigure(0, weight=2, uniform="imp")
        page.columnconfigure(1, weight=3, uniform="imp")
        page.rowconfigure(0, weight=1)
        gauche = tk.Frame(page, bg=FOND)
        gauche.grid(row=0, column=0, sticky="nsew", padx=(0, px(8)))
        gauche.columnconfigure(0, weight=1)
        gauche.rowconfigure(1, weight=1)

        cadre, corps = self.carte(gauche, "Fermer un poste")
        cadre.grid(row=0, column=0, sticky="ew")
        tk.Label(corps, text="Les épreuves déjà commencées et les scores ne changent pas. "
                             "Chaque équipe encore attendue à ce poste est envoyée sur un poste "
                             "libre qu'elle n'a pas fait, ou passe son tour au QG.",
                 font=f["corps"], bg=CARTE, fg=ENCRE_DOUCE, justify="left",
                 wraplength=px(330), anchor="w").pack(fill="x")
        self.choix_poste = ttk.Combobox(corps, state="readonly", font=f["corps"])
        self.choix_poste.pack(fill="x", pady=(px(14), 0))
        self.label_heure_fermeture = tk.Label(corps, text="", font=f["petit"], bg=CARTE,
                                              fg=ENCRE_DOUCE, anchor="w", justify="left",
                                              wraplength=px(330))
        self.label_heure_fermeture.pack(fill="x", pady=(px(6), px(14)))
        ttk.Button(corps, text="Fermer ce poste", style="Danger.TButton",
                   command=self.fermer_un_poste).pack(anchor="w")

        cadre, corps = self.carte(gauche, "État des postes")
        cadre.grid(row=1, column=0, sticky="nsew", pady=(px(16), 0))
        self.liste_etat = ttk.Treeview(corps, style="Liste.Treeview", show="tree", selectmode="none",
                                       columns=("etat",), height=6)
        self.liste_etat.column("#0", stretch=True)
        self.liste_etat.column("etat", width=px(90), anchor="e", stretch=False)
        self.liste_etat.tag_configure("ferme", foreground=ROUGE)
        self.liste_etat.tag_configure("ouvert", foreground=VERT_FONCE)
        self.liste_etat.pack(fill="both", expand=True)

        cadre, corps = self.carte(page, "À annoncer par talkie")
        cadre.grid(row=0, column=1, sticky="nsew", padx=(px(8), 0))
        self.annonces = tk.Text(corps, wrap="word", font=f["corps"], bg=CARTE, fg=ENCRE,
                                relief="flat", bd=0, highlightthickness=0, padx=0, pady=0,
                                spacing1=px(4), spacing3=px(4), state="disabled", height=10)
        self.annonces.tag_configure("titre", font=f["grand"], spacing3=px(10))
        self.annonces.tag_configure("doux", foreground=ENCRE_DOUCE)
        self.annonces.pack(fill="both", expand=True)
        self.bouton_planning_postes = ttk.Button(
            corps, text="Voir le planning par poste", style="Secondaire.TButton",
            command=lambda: (self.choisir_vue("postes"), self.aller("planning")))
        self.ecrire_annonces([], "Aucune fermeture pour l'instant. Les annonces à faire "
                                 "s'afficheront ici après la fermeture d'un poste.")

    def ecrire_annonces(self, lignes, vide=None):
        self.annonces.configure(state="normal")
        self.annonces.delete("1.0", tk.END)
        if vide:
            self.annonces.insert(tk.END, vide, "doux")
            self.bouton_planning_postes.pack_forget()
        else:
            for k, ligne in enumerate(lignes):
                self.annonces.insert(tk.END, ligne + ("\n" if k < len(lignes) - 1 else ""),
                                     "titre" if k == 0 else "")
            self.bouton_planning_postes.pack(anchor="w", pady=(self.px(12), 0))
        self.annonces.configure(state="disabled")

    def maj_imprevu(self):
        jeu = self.jeu
        ouverts = [p.nom for p in jeu.postes if p.ouvert]
        self.choix_poste.configure(values=ouverts)
        if self.choix_poste.get() not in ouverts:
            self.choix_poste.set(ouverts[0] if ouverts else "")
        maintenant, _ = self.heure_affichage()
        self.label_heure_fermeture.configure(
            text=f"Fermeture à {maintenant:%Hh%M}. Change l'heure en haut à droite si besoin.")
        self.liste_etat.delete(*self.liste_etat.get_children())
        for poste in jeu.postes:
            self.liste_etat.insert("", "end", text=poste.nom,
                                   values=("Ouvert" if poste.ouvert else "Fermé",),
                                   tags=("ouvert" if poste.ouvert else "ferme",))

    def fermer_un_poste(self):
        # F-06 : un animateur est malade, on ferme son poste et on replace les équipes attendues
        if not self.rotation_prete():
            self.message("il faut d'abord créer le jeu et calculer la rotation.", True)
            return
        try:
            maintenant = self.heure_choisie()
            nom = self.choix_poste.get().strip()
            trouves = [p for p in self.jeu.postes if p.ouvert and p.nom.lower() == nom.lower()]
            if len(trouves) == 0:
                raise ErreurJeu(f"aucun poste ouvert ne s'appelle « {nom} ».")
            poste = trouves[0]
            if not messagebox.askyesno("Fermer le poste ?",
                                       f"Fermer le poste « {poste.nom} » à {maintenant:%Hh%M} ? "
                                       "Les équipes qui y sont encore attendues seront replacées."):
                self.message("Poste gardé ouvert.", info=True)
                return
            deplaces = self.jeu.fermer_poste(poste, maintenant)
        except ErreurJeu as erreur:
            self.message(erreur, True)
            return
        self.message(f"Poste « {poste.nom} » fermé : {len(deplaces)} équipe(s) replacée(s).")
        self.sauvegarder_jeu()
        self.positionner_scores = False  # la page Scores montrera les nouveaux postes
        self.rafraichir_page()
        titre = f"Poste « {poste.nom} » fermé à {maintenant:%Hh%M}"
        self.ecrire_annonces([titre] + lignes_fermeture(poste, maintenant, deplaces)[1:])

    # ---------- Au démarrage ----------

    def reprendre_jeu(self):
        # On propose de reprendre le jeu sauvegardé, s'il y en a un (ENF-04)
        try:
            sauve = charger()
        except ErreurJeu as erreur:
            self.message(f"{erreur} Elle sera remplacée au prochain enregistrement.", True)
            return
        if sauve is None:
            return
        if not messagebox.askyesno("Reprendre le jeu ?",
                                   f"Un jeu sauvegardé a été trouvé : « {sauve.nom} » "
                                   f"({sauve.nombre_scores()} score(s)). Le reprendre ?"):
            return
        self.jeu = sauve
        self.vider_scores()
        self.message(f"Jeu « {sauve.nom} » repris ({sauve.nombre_scores()} score(s)).")
        self.aller("planning" if sauve.a_une_rotation() else "preparer")


def main():
    activer_dpi()
    Application().fenetre.mainloop()


if __name__ == "__main__":
    main()

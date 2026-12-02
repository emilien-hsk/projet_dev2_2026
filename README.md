# Grands jeux des Hérons

[![Tests](https://github.com/emilien-hsk/projet_dev2_2026/actions/workflows/tests.yml/badge.svg)](https://github.com/emilien-hsk/projet_dev2_2026/actions/workflows/tests.yml)

Outil de gestion des grands jeux scouts des Hérons (éclaireurs de Wavre), utilisé au QG sans connexion Internet. Il calcule la rotation des équipes entre les postes sans collision, affiche le planning par équipe et par poste, suit le jeu en direct, enregistre les scores et calcule le classement.

Projet de groupe du cours de Développement informatique II (EPHEC). La documentation complète (cahier des charges, modélisation, spécifications, validation, comptes-rendus) se trouve dans le [wiki du dépôt](https://github.com/emilien-hsk/projet_dev2_2026/wiki).

## Prérequis

- Python 3 (testé avec Python 3.12).
- Aucune bibliothèque à installer : le programme n'utilise que la bibliothèque standard (`datetime`, `enum`, `tkinter`, `unittest`).
- Aucune connexion Internet.

## Installation

```
git clone https://github.com/emilien-hsk/projet_dev2_2026.git
cd projet_dev2_2026
```

## Lancement

Interface en terminal :

```
python tui.py
```

Interface graphique :

```
python gui.py
```

Dans les deux interfaces, « Charger l'exemple » prépare le jeu « La malédiction du capitaine Barbe-Grise » (7 équipes, 6 postes, de 14h00 à 17h30). C'est le moyen le plus rapide de voir l'outil fonctionner.

## Tests

Depuis le dossier du projet :

```
python -m unittest -v
```

Les tests sont aussi lancés automatiquement par GitHub Actions à chaque push sur `main` et à chaque pull request (fichier `.github/workflows/tests.yml`), avec la couverture de code dans le journal de l'exécution. Le badge en haut de cette page indique si la dernière exécution a réussi.

| Fichier | Ce qui est testé |
|---|---|
| `test_preparation.py` | `GrandJeu.verifier_nom`, `tui.demander_heure` et l'ajout d'une équipe ou d'un poste après la rotation (préparation du jeu, F-01) |
| `test_suivi.py` | `Passage.etat`, `GrandJeu.passage_actuel` et `GrandJeu.passage_suivant` (suivi en direct, F-03) |
| `test_classement.py` | `Classement.lignes` (classement, F-05) |
| `test_planning.py` | `tui.ecrire_planning` (enregistrement du planning dans un fichier texte, EF-02.3) |

## Organisation du code

| Fichier | Rôle |
|---|---|
| `domaine.py` | Les données et les règles du jeu. Ni `print` ni `input` : les erreurs sont signalées par une `ErreurJeu`. |
| `tui.py` | L'interface en terminal (menu, saisies, affichages). |
| `gui.py` | L'interface graphique (Tkinter). |

## Équipe

HENSKENS Emilien, NANWOUNG KEUZOH Jason, TALA TAWEMBE William, VANROY Théo.

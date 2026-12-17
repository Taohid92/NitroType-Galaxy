# NitroType Galaxy

**NitroType Galaxy v1.2.0** est un jeu de course et de dactylographie développé en Python avec Pygame.

Le joueur participe à des courses en saisissant correctement des phrases. La progression et la précision de frappe permettent de battre les adversaires contrôlés par l'ordinateur ou de jouer avec d'autres personnes sur un réseau local (LAN).

## Fonctionnalités

- Mode solo avec **25 niveaux** de difficulté progressive.
- Courses contre trois adversaires contrôlés par l'ordinateur.
- Mesure du rythme de frappe en WPM (mots par minute).
- Mode multijoueur en réseau local (LAN), avec création et recherche de salons.
- Choix de la difficulté en multijoueur LAN.
- Sélection des niveaux et suivi de la progression.
- Enregistrement local des résultats et des paramètres audio.
- Effets sonores et musiques de course.

> Le menu indique également une option de jeu en ligne comme fonctionnalité à venir. Le multijoueur actuellement implémenté dans cette version est le mode LAN.

## Captures d'écran

Les captures d'écran du jeu pourront être ajoutées ici.

## Télécharger le jeu (Windows)

La version Windows compilée sera publiée dans la section **Releases** de ce dépôt.

[Consulter les versions et télécharger NitroType Galaxy](../../releases)

Lorsqu'une release est publiée, télécharge le fichier `.exe` qui lui est associé.

## Lancer depuis le code source

### Prérequis

- Python 3.12 recommandé (version utilisée dans l'environnement fourni avec le projet).
- pip.

### Installation

1. Clone le dépôt ou télécharge son code source.
2. Ouvre un terminal dans le dossier du projet.
3. Crée et active un environnement virtuel (recommandé) :

   ```bash
   python -m venv .venv
   ```

   Sous Windows :

   ```powershell
   .venv\Scripts\activate
   ```

4. Installe la dépendance :

   ```bash
   python -m pip install -r requirements.txt
   ```

5. Lance le jeu :

   ```bash
   python main.py
   ```

Conserve les fichiers et le dossier `assets/` à leur emplacement : le jeu utilise des chemins relatifs pour charger ses ressources.

## Commandes

| Touche | Action |
|---|---|
| Flèches haut / bas | Naviguer dans les menus |
| Flèches gauche / droite | Régler le volume ou choisir un niveau |
| Entrée | Valider un choix |
| Espace | Passer l'introduction |
| Échap | Revenir en arrière ou ouvrir le menu de pause selon l'écran |
| Souris | Sélectionner les éléments interactifs |

Les commandes spécifiques affichées à l'écran pendant les salons et les courses restent prioritaires.

## Structure du projet

```text
NitroType-Galaxy/
├── assets/          # Sons et musiques
├── main.py          # Point d'entrée
├── menu.py          # Menus et navigation
├── fenetre.py       # Gestion de l'affichage
├── race.py          # Logique des courses
├── levels.py        # Niveaux, textes et adversaires IA
├── network.py       # Multijoueur LAN
├── effects.py       # Effets visuels et sonores
├── save.py          # Sauvegarde locale
├── ui.py            # Éléments d'interface
├── utils.py         # Fonctions utilitaires
├── requirements.txt
├── .gitignore
└── README.md
```

## Sauvegardes

Le jeu crée et met à jour un fichier `save.json` local pour conserver la progression et les paramètres. Ce fichier est propre à chaque joueur et ne doit pas être partagé dans le dépôt.

## Auteur

**Taohid92**

## Licence

Le code source de ce projet est distribué sous licence MIT. Consulte le fichier `LICENSE`.

**Note concernant les ressources :** avant de publier le dépôt sous licence MIT, vérifie que tu possèdes les droits nécessaires pour redistribuer tous les sons, musiques, images et autres ressources incluses. La licence MIT ne peut pas accorder des droits que tu ne possèdes pas sur des éléments tiers.

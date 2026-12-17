import copy
import json
import os

# Nom du fichier de sauvegarde
FILE = "save.json"

# Volumes par défaut des 4 sons du jeu (0.0 à 1.0)
DEFAULT_VOLUMES = {
    "menu_music": 0.4,
    "race_music": 0.2,
    "click": 0.4,
    "error": 0.4,
    "race_fx": 0.5,     # effets de course : compte à rebours, klaxon, victoire, défaite
    "engine": 0.5       # moteur (boucle engine_loop.wav)
}

# Valeurs par défaut si le fichier n'existe pas encore
DEFAULT = {
    "level": 1,
    "unlocked_level": 1,
    "best_wpm": 0.0,
    "races_won": 0,
    "volumes": dict(DEFAULT_VOLUMES)
}


def get_volume(data, key):
    """Volume (0.0 à 1.0) d'un son ; valeur par défaut si absent ou invalide."""
    volumes = data.get("volumes")
    value = volumes.get(key, DEFAULT_VOLUMES[key]) if isinstance(volumes, dict) else DEFAULT_VOLUMES[key]
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = DEFAULT_VOLUMES[key]
    return min(1.0, max(0.0, value))

def load():
    """Charge les données depuis le fichier JSON. Recree le fichier s'il est absent."""
    if not os.path.exists(FILE):
        save(DEFAULT)
        return copy.deepcopy(DEFAULT)

    try:
        with open(FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        # En cas de fichier corrompu ou illisible, on charge les valeurs par défaut
        save(DEFAULT)
        return copy.deepcopy(DEFAULT)

def save(data):
    """Sauvegarde les données actuelles dans le fichier JSON."""
    try:
        with open(FILE, "w") as f:
            json.dump(data, f, indent=4)
    except IOError as e:
        print(f"Erreur lors de la sauvegarde : {e}")
import os
import sys


def resource_path(relative_path):
    """Chemin d'un fichier du jeu : fonctionne en script Python comme en .exe (PyInstaller)."""
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

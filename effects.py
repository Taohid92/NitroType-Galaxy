"""Effets de course : moteur qui suit la vitesse, retour de frappe, traînée et lignes de vitesse.
Si un fichier audio manque, le jeu continue sans le son concerné (un avertissement est affiché)."""
import random
from collections import deque

import pygame

from ui import GREEN, WHITE, RED
from utils import resource_path

ENGINE_FILE = "assets/engine_loop.wav"   # son moteur unique ; son volume suit la vitesse
DIM_TEXT = (120, 120, 140)


def load_fx(path, volume):
    """Charge un son ponctuel ; retourne None (avec un avertissement) s'il est introuvable."""
    try:
        snd = pygame.mixer.Sound(resource_path(path))
        snd.set_volume(volume)
        return snd
    except (pygame.error, OSError) as e:
        print(f"Avertissement : son '{path}' indisponible ({e})")
        return None


class EngineSound:
    """Moteur en boucle (engine_loop.wav) : le volume suit la vitesse.
    ratio = vitesse / vitesse max de la voiture (0 à 1)."""

    def __init__(self, volume):
        self.sound = None
        self.channel = None
        try:
            self.sound = pygame.mixer.Sound(resource_path(ENGINE_FILE))
            self.sound.set_volume(volume)
        except (pygame.error, OSError) as e:
            print(f"Avertissement : moteur '{ENGINE_FILE}' indisponible ({e})")

    def start(self):
        self.stop()
        if self.sound is not None:
            channel = self.sound.play(loops=-1)
            if channel is not None:
                channel.set_volume(0.3)
                self.channel = channel

    def update(self, ratio):
        if self.channel is None:
            return
        r = min(1.0, max(0.0, ratio))
        self.channel.set_volume(0.3 + 0.7 * r)   # 30 % à l'arrêt, 100 % à pleine vitesse

    def stop(self):
        if self.channel is not None:
            self.channel.stop()
        self.channel = None


def draw_typed_text(surface, font, text, typed, x, y, error=False):
    """Texte à taper : lettres justes en vert, lettre courante surlignée (rouge après une faute),
    lettres restantes en gris. Retourne la position x de fin."""
    cx = x
    for i, ch in enumerate(text):
        width = font.size(ch)[0]
        if i < len(typed):
            color = GREEN
        elif i == len(typed):
            color = RED if error else WHITE
            pygame.draw.rect(surface, (45, 45, 80), (cx, y - 2, max(width, 4), font.get_height()))
        else:
            color = DIM_TEXT
        surface.blit(font.render(ch, True, color), (cx, y))
        cx += width
    return cx


class Trail:
    """Traînée de la voiture : ses dernières positions, plus pâles, visibles quand elle va vite."""

    def __init__(self, length=4):
        self.points = deque(maxlen=length)

    def push(self, x):
        self.points.append(x)

    def clear(self):
        self.points.clear()

    def draw(self, surface, y, width, height, color, ratio):
        if ratio < 0.35 or not self.points:
            return
        n = len(self.points)
        for i, x in enumerate(self.points):          # du plus ancien au plus récent
            alpha = int(90 * (i + 1) / (n + 1) * ratio)
            ghost = pygame.Surface((width, height), pygame.SRCALPHA)
            pygame.draw.rect(ghost, (color[0], color[1], color[2], alpha), (0, 0, width, height), border_radius=6)
            surface.blit(ghost, (x, y))


def draw_speed_streaks(surface, ratio, top, bottom, width):
    """Lignes de vitesse sur la piste : leur nombre et leur longueur suivent la vitesse."""
    if ratio < 0.2:
        return
    for _ in range(int(ratio * 18)):
        length = random.randint(40, 40 + int(ratio * 160))
        x = random.randint(0, width)
        y = random.randint(top, bottom)
        streak = pygame.Surface((length, 2), pygame.SRCALPHA)
        streak.fill((255, 255, 255, int(60 + 120 * ratio)))
        surface.blit(streak, (x, y))


class Parallax:
    """Décor en trois couches (lointain, moyen, proche) qui défilent à des vitesses différentes.
    La couche la plus proche défile le plus vite : c'est ce qui donne la sensation de profondeur.
    Le défilement suit la caméra, donc il s'arrête quand la voiture s'arrête."""

    SPAN = 2400          # longueur avant répétition du motif

    # (facteur de défilement, hauteur min, hauteur max, couleur, largeur min, largeur max, espacement)
    LAYERS = [
        (0.10, 60, 140, (34, 34, 60), 40, 90, 110),     # lointain
        (0.30, 90, 190, (26, 26, 50), 60, 120, 150),    # moyen
        (0.60, 120, 230, (18, 18, 38), 90, 170, 210),   # proche
    ]
    HORIZON = 270        # ligne d'horizon : le décor repose sur la piste

    def __init__(self, seed=7):
        rng = random.Random(seed)
        self.layers = []
        for factor, h_min, h_max, color, w_min, w_max, spacing in self.LAYERS:
            items = []
            x = 0
            while x < self.SPAN:
                items.append((x, rng.randint(w_min, w_max), rng.randint(h_min, h_max)))
                x += spacing + rng.randint(0, spacing // 2)
            self.layers.append((factor, items, color))

    def draw(self, surface, camera_x):
        for factor, items, color in self.layers:
            offset = camera_x * factor
            for x, w, h in items:
                for base in (x, x - self.SPAN):                 # répétition à gauche et à droite
                    sx = int(base - offset) % (2 * self.SPAN) - self.SPAN
                    if -w < sx < 1200:
                        pygame.draw.rect(surface, color, (sx, self.HORIZON - h, w, h))


def ghost_distance(track, t):
    """Distance parcourue par le fantôme au temps t (interpolation linéaire entre les relevés)."""
    if not track:
        return 0.0
    if t <= track[0][0]:
        return track[0][1]
    for (t0, d0), (t1, d1) in zip(track, track[1:]):
        if t0 <= t <= t1:
            return d0 + (d1 - d0) * ((t - t0) / (t1 - t0) if t1 > t0 else 0.0)
    return track[-1][1]


def draw_ghost(surface, x, y, width=85, height=32):
    """Voiture fantôme : contour clair et transparent, sans effet sur la course."""
    ghost = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(ghost, (150, 220, 255, 70), (0, 0, width, height), border_radius=8)
    pygame.draw.rect(ghost, (150, 220, 255, 150), (0, 0, width, height), width=2, border_radius=8)
    surface.blit(ghost, (x, y))


def save_best_ghost(data, level, time_s, track):
    """Garde la meilleure course (temps le plus court) de chaque niveau comme fantôme."""
    ghosts = data.setdefault("ghosts", {})
    key = str(level)
    current = ghosts.get(key)
    if current is None or time_s < current["time"]:
        ghosts[key] = {"time": round(time_s, 2),
                       "track": [[round(t, 2), round(d, 1)] for t, d in track]}
        return True
    return False

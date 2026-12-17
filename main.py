import pygame
import sys
import time
import os
import random
from menu import menu
from race import race
from save import load, save, DEFAULT_VOLUMES
from ui import GREEN, WHITE, BLUE, RED
from fenetre import init_display
from utils import resource_path



pygame.init()

# 🪟 FENÊTRE REDIMENSIONNABLE (voir fenetre.py)
# Le jeu dessine toujours en 1200x800 ; le rendu est adapté à la taille de la fenêtre
# et la position de la souris est convertie automatiquement.
screen = init_display()
pygame.display.set_caption("NitroType Galaxy")

# 🎨 CHANGER L'ICÔNE DE LA FENÊTRE
# pygame ne lit pas tous les formats .ico : on utilise TypeGame.png s'il existe
icon_png = resource_path("TypeGame.png")
try:
    if os.path.exists(icon_png):
        game_icon = pygame.image.load(icon_png)
    else:
        game_icon = pygame.image.load(resource_path("TypeGame.ico"))
    pygame.display.set_icon(game_icon)
except Exception as e:
    print(f"Icône de la fenêtre non chargée (le jeu continue) : {e}")

font = pygame.font.SysFont("Arial", 32)
# Polices spéciales pour le style réaliste / arcade
font_title = pygame.font.SysFont("Impact", 74)
font_subtitle = pygame.font.SysFont("Arial", 24, bold=True)

# ==========================================
# 1️⃣ ÉCRAN DE DÉMARRAGE (IMAGE)
# ==========================================
image_path = resource_path("TypeGame.jpg")
if os.path.exists(image_path):
    try:
        splash_img = pygame.image.load(image_path)
        splash_img = pygame.transform.scale(splash_img, (1200, 800))
        # Affichage de l'image 2 secondes, sans geler la fenêtre ; une touche ou un clic la passe
        splash_clock = pygame.time.Clock()
        splash_end = time.time() + 2.0
        while time.time() < splash_end:
            screen.blit(splash_img, (0, 0))
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                    splash_end = 0
            splash_clock.tick(30)
    except Exception as e:
        print(f"Erreur image de démarrage : {e}")

# ==========================================
# 2️⃣ ÉCRAN INTRO STYLE RÉALISTE / ARCADE (Nitro TypeGame 2D)
# ==========================================
intro_running = True
clock = pygame.time.Clock()
alpha_fade = 0  # Pour l'effet de fondu progressif du titre
stars = [{"x": random.randint(0, 1200), "y": random.randint(0, 700), "speed": random.uniform(2, 6)} for _ in range(50)]

start_intro_time = time.time()

while intro_running:
    clock.tick(60)
    screen.fill((10, 5, 25))  # Fond violet ultra sombre cyberpunk

    # Dessin et animation du fond étoilé (effet de vitesse réaliste)
    for star in stars:
        star["x"] -= star["speed"]
        if star["x"] < 0:
            star["x"] = 1200
            star["y"] = random.randint(0, 700)
        # Plus l'étoile va vite, plus elle est brillante (effet de profondeur)
        brightness = min(255, int(star["speed"] * 40))
        pygame.draw.circle(screen, (brightness, brightness, 255), (int(star["x"]), int(star["y"])), 2)

    # Augmentation progressive de l'opacité (Fade-in)
    if alpha_fade < 255:
        alpha_fade += 5

    # --- Création du Titre Principal Stylisé (Ombre + Texte) ---
    # 1. Ombre portée (effet de profondeur 3D)
    title_shadow = font_title.render("Nitro TypeGame 2D", True, (15, 0, 50))
    title_shadow.set_alpha(alpha_fade)
    shadow_rect = title_shadow.get_rect(center=(600 + 4, 320 + 4))
    screen.blit(title_shadow, shadow_rect)

    # 2. Texte principal (Bleu Cyan Néon électrique)
    title_surface = font_title.render("Nitro TypeGame 2D", True, BLUE)
    title_surface.set_alpha(alpha_fade)
    title_rect = title_surface.get_rect(center=(600, 320))
    screen.blit(title_surface, title_rect)

    # --- Sous-titre Clignotant "Chargement..." ---
    if int(time.time() * 2) % 2 == 0:  # Clignotement toutes les demi-secondes
        sub_surface = font_subtitle.render("CHARGEMENT DU SYSTÈME...", True, GREEN)
        sub_rect = sub_surface.get_rect(center=(600, 420))
        screen.blit(sub_surface, sub_rect)

    pygame.display.flip()

    # Quitter l'intro après 3 secondes automatique ou si on appuie sur Entrée/Espace
    if time.time() - start_intro_time > 3.0:
        intro_running = False

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        if event.type == pygame.KEYDOWN:
            if event.key in [pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE]:
                intro_running = False

# ==========================================
# 3️⃣ CHARGEMENT DES DONNÉES
# ==========================================
data = load()

# Initialisations de sécurité pour le dictionnaire de données
if "level" not in data: data["level"] = 1
if "unlocked_level" not in data: data["unlocked_level"] = 1
if "best_wpm" not in data: data["best_wpm"] = 0
if "races_won" not in data: data["races_won"] = 0
if "ghost" not in data: data["ghost"] = True
if not isinstance(data.get("ghosts"), dict): data["ghosts"] = {}
if not isinstance(data.get("volumes"), dict): data["volumes"] = dict(DEFAULT_VOLUMES)

# ==========================================
# 4️⃣ BOUCLE PRINCIPALE AVEC SUPPORT LAN
# ==========================================
choice = "menu"  # État initial
network_manager = None  # Stockera le manager de réseau si actif

while True:
    # Si l'état est "menu", on affiche le menu principal
    if choice == "menu":
        # On coupe proprement le socket réseau précédent s'il existait encore
        if network_manager:
            network_manager.stop()
            network_manager = None
            
        menu_return = menu(screen, font, data)
        
        # Gestion du retour dynamique (tuple pour le LAN, string pour le Solo)
        if isinstance(menu_return, tuple):
            choice, network_manager = menu_return
        else:
            choice = menu_return
            network_manager = None

    if choice == "quit":
        if network_manager:
            network_manager.stop()
        break

    if choice == "new":
        data = {
            "level": 1,
            "unlocked_level": 1,
            "best_wpm": 0,
            "races_won": 0,
            "volumes": data.get("volumes", dict(DEFAULT_VOLUMES)),  # les réglages de volume sont conservés
            "ghost": data.get("ghost", True),                       # réglage du fantôme conservé
            "ghosts": {},                                           # nouvelle partie : fantômes remis à zéro
        }
        save(data)
        choice = "play"

    elif choice == "continue":
        data["level"] = data.get("unlocked_level", 1)
        choice = "play"

    elif choice == "play_selected":
        choice = "play"

    elif choice == "retry":
        # Recommencer la course du même niveau (niveau inchangé dans data)
        choice = "play"

    # Lancement de la course (Solo ou Multijoueur LAN)
    if choice == "play" or choice == "play_network":
        # On passe l'instance réseau à la course (il vaudra None en mode Solo)
        result, updated_data = race(screen, font, data, network_manager=network_manager)
        if updated_data:
            data = updated_data
        save(data)

        # L'action renvoyée par race.py détermine la prochaine action (ex: "menu")
        choice = result
        if choice == "rematch":          # revanche : même connexion, nouvelle manche
            choice = "play_network"

pygame.quit()
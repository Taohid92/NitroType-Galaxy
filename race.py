import pygame
import sys
import time
import random
from collections import deque
from ui import GRAY, GREEN, WHITE, RED, BLUE, AI_COLORS
from levels import generate_text, get_ai_speeds, generate_lan_text, LAN_DIFFICULTIES, LAN_DIFFICULTY_LABELS
from save import get_volume
from effects import (EngineSound, Trail, Parallax, draw_typed_text, draw_speed_streaks, load_fx,
                     ghost_distance, draw_ghost, save_best_ghost)
from utils import resource_path

# ==========================================================
# RÉGLAGES DE LA PHYSIQUE DE LA VOITURE (modifiables ici)
# ==========================================================
CHAR_WIDTH = 120        # px parcourus par lettre : la ligne d'arrivée = fin du texte
KEY_BOOST = 1.8         # impulsion de vitesse (px/image) à chaque lettre correcte (comme à l'origine)
FRICTION = 0.02         # vitesse perdue par image (px/image) : glisse longue et progressive (comme à l'origine)
ERROR_SLOWDOWN = 0.25   # facteur de vitesse après une erreur (0.25 = on perd 75 % de la vitesse)
MAX_LAG = 360           # la voiture ne peut pas rester à plus de 3 lettres derrière ta vraie progression

# True  : la vitesse atteinte en tapant suit ton rythme de frappe (plafonnée par la voiture choisie).
#         Dépasser un bot à l'écran veut alors dire que tu tapes plus vite que lui.
# False : exactement l'ancienne physique (la voiture monte toujours à sa vitesse maximale).
LIMIT_SPEED_TO_TYPING_PACE = True
PACE_WINDOW = 6         # nombre de dernières lettres utilisées pour mesurer le rythme de frappe
PACE_MIN_CAP = 4.0      # vitesse minimale autorisée aux premières lettres (px/image)
LAG_CATCHUP = 0.01      # rattrapage : vitesse autorisée en plus par px de retard sur ta vraie progression


GARAGE = [
        {"name": "Standard Cyan", "color": (0, 190, 255), "max_speed": 16.0, "req_level": 1},
        {"name": "Fusée Rouge",   "color": (255, 40, 40),  "max_speed": 21.0, "req_level": 5},
        {"name": "Proto Vert",     "color": (40, 255, 100), "max_speed": 25.0, "req_level": 10},
        {"name": "Hypercar Or",    "color": (255, 215, 0),  "max_speed": 30.0, "req_level": 15},
        {"name": "Quantum Violet", "color": (180, 50, 255), "max_speed": 36.5, "req_level": 18},
        {"name": "Plasma Éclair",  "color": (255, 100, 0),  "max_speed": 44.0, "req_level": 25}
]

def car_style(car_index):
    """(nom, couleur) d'une voiture du garage. Index invalide -> première voiture."""
    try:
        idx = int(car_index)
    except (TypeError, ValueError):
        idx = 0
    if not 0 <= idx < len(GARAGE):
        idx = 0
    return GARAGE[idx]["name"], GARAGE[idx]["color"]


def typing_pace_speed(key_times, now):
    """Vitesse (px/image à 60 images/s) correspondant au rythme de frappe des 2 dernières secondes.
    Retourne 0.0 s'il y a moins de 2 lettres récentes."""
    recent = [t for t in key_times if now - t <= 2.0]
    if len(recent) < 2:
        return 0.0
    letters_per_second = (len(recent) - 1) / max(0.05, recent[-1] - recent[0])
    return letters_per_second * CHAR_WIDTH / 60.0


def boost_speed(speed, max_speed, pace_speed, lag=0.0):
    """Nouvelle vitesse après une lettre correcte. Ne réduit jamais la vitesse déjà acquise.
    lag = retard (px) de la voiture sur ta vraie progression de frappe (négatif = en avance) :
    la voiture rattrape son retard au lieu de rester à la traîne."""
    limit = max_speed
    if LIMIT_SPEED_TO_TYPING_PACE:
        limit = min(limit, max(PACE_MIN_CAP, pace_speed + LAG_CATCHUP * lag))
    return max(speed, min(limit, speed + KEY_BOOST))


def build_live_ranking(entries):
    """Classement en direct. entries : liste de dicts {name, color, progress, finish_time, me}.
    Ceux qui ont fini passent d'abord (le plus rapide devant), puis les autres selon leur progression
    de frappe ; à égalité, le joueur est classé après les autres. Retourne la liste triée."""
    def sort_key(entry):
        if entry["finish_time"] is not None:
            return (0, entry["finish_time"], 0.0, entry["me"])
        return (1, 0.0, -entry["progress"], entry["me"])
    return sorted(entries, key=sort_key)


def draw_live_ranking(screen, title_font, row_font, ranking):
    """Petite fenêtre « RANG k/n » avec la liste des pilotes, en bas à droite de l'écran."""
    x, y, w, h = 880, 640, 300, 150
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    panel.fill((15, 15, 30, 215))
    screen.blit(panel, (x, y))
    pygame.draw.rect(screen, BLUE, (x, y, w, h), width=2, border_radius=10)

    my_rank = next((i + 1 for i, e in enumerate(ranking) if e["me"]), len(ranking))
    gold = (255, 215, 0)
    title = title_font.render(f"RANG {my_rank}/{len(ranking)}", True, gold if my_rank == 1 else WHITE)
    screen.blit(title, (x + 14, y + 8))

    for i, entry in enumerate(ranking[:4]):
        row_y = y + 44 + i * 25
        if entry["me"]:
            pygame.draw.rect(screen, (35, 60, 95), (x + 6, row_y - 2, w - 12, 24), border_radius=6)
        screen.blit(row_font.render(str(i + 1), True, gold if i == 0 else WHITE), (x + 14, row_y))
        pygame.draw.rect(screen, entry["color"], (x + 36, row_y + 5, 12, 12), border_radius=3)
        name = entry["name"][:11]
        screen.blit(row_font.render(name, True, GREEN if entry["me"] else WHITE), (x + 56, row_y))
        if entry["finish_time"] is not None:
            info, info_color = "FINI", GREEN
        else:
            info, info_color = f"{min(99, int(entry['progress'] * 100))}%", GRAY
        info_img = row_font.render(info, True, info_color)
        screen.blit(info_img, (x + w - 14 - info_img.get_width(), row_y))


def update_car(player_x, player_speed, typed_len, start_x, finish_x, step):
    """Inertie de la voiture sur `step` images (1.0 = une image à 60 images/s) :
    elle ralentit progressivement (FRICTION), sans jamais dépasser la ligne d'arrivée
    ni rester à plus de MAX_LAG px derrière ta vraie progression de frappe.
    Retourne (player_x, player_speed)."""
    player_speed = max(0.0, player_speed - FRICTION * step)
    player_x += player_speed * step
    player_x = max(player_x, start_x + typed_len * CHAR_WIDTH - MAX_LAG)
    player_x = min(player_x, finish_x)
    return player_x, player_speed


def draw_pause_menu(screen, font, selected, options, title="PAUSE", subtitle=None):
    overlay = pygame.Surface((1200, 800), pygame.SRCALPHA) # Ajusté à 800 pour ta nouvelle taille
    overlay.fill((10, 10, 30, 220))
    screen.blit(overlay, (0, 0))

    img_title = font.render(title, True, RED)
    screen.blit(img_title, img_title.get_rect(center=(600, 250)))
    if subtitle:
        img_sub = font.render(subtitle, True, GRAY)
        screen.blit(img_sub, img_sub.get_rect(center=(600, 300)))

    for i, opt in enumerate(options):
        color = GREEN if i == selected else GRAY
        txt = font.render(f"> {opt} <" if i == selected else opt, True, color)
        screen.blit(txt, txt.get_rect(center=(600, 350 + i * 60)))

# --- FONCTION DE DESSIN UNIQUE POUR CHAQUE TYPE DE VOITURE ---
def draw_unique_car(screen, x, y, car_name, color, current_speed):
    width, height = 85, 32
    if car_name == "Hypercar Or": width, height = 90, 34
    elif car_name in ["Quantum Violet", "Plasma Éclair"]: width, height = 95, 30
    elif car_name == "Bot 1 (Orange)" or "Joueur_" in car_name: width, height = 82, 34

    if current_speed > 2.0:
        num_lines = int(current_speed * 1.5)
        for _ in range(num_lines):
            max_bound = max(16, int(current_speed * 4))
            line_length = random.randint(15, max_bound)
            offset_y = random.randint(-4, height + 4)
            offset_x = random.randint(-20, width - 10)
            wind_surface = pygame.Surface((line_length, 2), pygame.SRCALPHA)
            wind_surface.fill((255, 255, 255, 130))
            screen.blit(wind_surface, (x + offset_x - line_length, y + offset_y))

    pygame.draw.ellipse(screen, (5, 5, 12), (x - 8, y + height - 6, width + 16, 14))

    if car_name == "Standard Cyan" or car_name == "Bot 3 (Jaune)":
        pygame.draw.rect(screen, color, (x, y, width, height), border_radius=10)
        pygame.draw.rect(screen, (20, 25, 40), (x + 25, y + 4, 32, height - 8), border_radius=5)
        pygame.draw.rect(screen, (40, 40, 45), (x, y + 6, 6, height - 12))

    elif car_name == "Fusée Rouge":
        points = [(x, y + 6), (x + width - 25, y), (x + width, y + height//2), (x + width - 25, y + height), (x, y + height - 6)]
        pygame.draw.polygon(screen, color, points)
        pygame.draw.polygon(screen, (20, 25, 40), [(x + 20, y + 6), (x + 50, y + 8), (x + 50, y + height - 8), (x + 20, y + height - 6)])
        pygame.draw.line(screen, WHITE, (x, y + 2), (x - 12, y - 4), 4)
        pygame.draw.line(screen, WHITE, (x, y + height - 2), (x - 12, y + height + 4), 4)

    elif car_name == "Proto Vert" or car_name == "Bot 2 (Violet)":
        pygame.draw.rect(screen, color, (x, y + 2, width, height - 4), border_radius=4)
        pygame.draw.rect(screen, (10, 10, 15), (x + 40, y + 4, 35, height - 8), border_radius=2)
        pygame.draw.rect(screen, color, (x + 10, y + height//2 - 2, 30, 4))
        pygame.draw.rect(screen, (30, 30, 35), (x - 4, y, 6, height), border_radius=1)

    elif car_name == "Hypercar Or":
        pygame.draw.rect(screen, color, (x, y, width, height), border_radius=5)
        pygame.draw.rect(screen, (20, 20, 25), (x + width - 15, y + 2, 12, 4))
        pygame.draw.rect(screen, (20, 20, 25), (x + width - 15, y + height - 6, 12, 4))
        pygame.draw.rect(screen, (15, 20, 35), (x + 30, y + 3, 25, height - 6), border_radius=8)
        pygame.draw.rect(screen, (20, 20, 20), (x - 8, y - 2, 6, height + 4), border_radius=2)

    elif car_name == "Quantum Violet" or car_name == "Bot 1 (Orange)":
        pygame.draw.rect(screen, color, (x, y, width - 20, height), border_radius=6)
        pygame.draw.rect(screen, color, (x + width - 20, y + 6, 20, height - 12), border_radius=4)
        pygame.draw.ellipse(screen, (30, 40, 60), (x + 20, y + 4, 30, height - 8))

    elif car_name == "Plasma Éclair":
        pygame.draw.polygon(screen, color, [(x, y), (x + width - 40, y), (x + width, y + height//2), (x + width - 40, y + height), (x, y + height)])
        pygame.draw.polygon(screen, (0, 150, 255), [(x + 40, y + 8), (x + width - 10, y + height//2), (x + 40, y + height - 8)])
        pygame.draw.rect(screen, color, (x - 6, y - 4, 10, 4), border_radius=1)
        pygame.draw.rect(screen, color, (x - 6, y + height, 10, 4), border_radius=1)

    pygame.draw.circle(screen, (255, 255, 200), (x + width - 4, y + 8), 3)
    pygame.draw.circle(screen, (255, 255, 200), (x + width - 4, y + height - 8), 3)
    wheel_radius = 8 if car_name != "Bot 1 (Orange)" else 10
    for wheel_x in [x + 18, x + width - 18]:
        pygame.draw.circle(screen, (15, 15, 18), (wheel_x, y + height), wheel_radius)
        pygame.draw.circle(screen, (200, 200, 210), (wheel_x, y + height), 3)


def show_victory_popup(screen, font, current_level, won=True):
    """Retourne "next" / "menu" (victoire) ou "retry" / "menu" (défaite)."""
    if won:
        if current_level < 25:
            first_text = f"Niveau Suivant (Niveau {current_level + 1})"
        else:
            first_text = "Niveau Suivant (Déjà au Max)"
        first_action = "next"
        title_text = "NIVEAU REUSSI !"
        main_color = (0, 255, 0)
    else:
        first_text = "Réessayer"
        first_action = "retry"
        title_text = "COURSE PERDUE !"
        main_color = (255, 70, 70)

    options = [first_text, "Retour au Menu Principal"]
    selected = 0
    clock = pygame.time.Clock()

    while True:
        clock.tick(60)
        mouse_pos = pygame.mouse.get_pos()

        pygame.draw.rect(screen, (20, 15, 40), (350, 250, 500, 300), border_radius=15)
        pygame.draw.rect(screen, main_color, (350, 250, 500, 300), width=3, border_radius=15)

        title_surface = font.render(title_text, True, main_color)
        screen.blit(title_surface, (600 - title_surface.get_width() // 2, 280))

        option_rects = []
        for i, option in enumerate(options):
            text_str = f"> {option} <" if i == selected else option
            text_color = main_color if i == selected else (255, 255, 255)

            option_surface = font.render(text_str, True, text_color)
            text_w, text_h = option_surface.get_size()

            text_x = 600 - text_w // 2
            text_y = 380 + i * 60
            rect = pygame.Rect(text_x, text_y, text_w, text_h)
            option_rects.append(rect)

            screen.blit(option_surface, (text_x, text_y))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEMOTION:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        if i == 0: return first_action
                        else: return "menu"

            if event.type == pygame.KEYDOWN:
                if event.key in [pygame.K_UP, pygame.K_DOWN]:
                    selected = (selected + 1) % len(options)
                elif event.key == pygame.K_RETURN:
                    if selected == 0: return first_action
                    else: return "menu"

def wait_ms(ms):
    """Attente qui garde la fenêtre réactive. Retourne False si la fenêtre a été fermée."""
    clock = pygame.time.Clock()
    end = time.time() + ms / 1000.0
    while time.time() < end:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
        clock.tick(60)
    return True


def show_message(screen, font, text, seconds=2.5):
    """Affiche un message par-dessus l'écran. Retourne False si la fenêtre a été fermée."""
    overlay = pygame.Surface((1200, 800), pygame.SRCALPHA)
    overlay.fill((10, 10, 30, 230))
    screen.blit(overlay, (0, 0))
    img = font.render(text, True, RED)
    screen.blit(img, img.get_rect(center=(600, 400)))
    pygame.display.flip()
    return wait_ms(int(seconds * 1000))


def load_sound(path, volume):
    """Charge un son ; retourne None (avec un avertissement) s'il est introuvable ou illisible."""
    try:
        snd = pygame.mixer.Sound(resource_path(path))
        snd.set_volume(volume)
        return snd
    except (pygame.error, OSError) as e:
        print(f"Avertissement : son '{path}' indisponible ({e})")
        return None




MULTIPLAYER_SENTENCES = 2   # nombre de phrases du texte LAN « normal »


def generate_multiplayer_text(seed=None, difficulty="normal"):
    """Texte du mode LAN. Même graine et même difficulté = même texte pour tous les joueurs.
    normal : MULTIPLAYER_SENTENCES phrases assemblées ici ; facile / difficile / expert : voir levels.py."""
    if difficulty in LAN_DIFFICULTIES and difficulty != "normal":
        return generate_lan_text(seed, difficulty)
    rng = random.Random(seed)
    p1 = ["les bolides s elancent", "les moteurs hurlent", "la course commence", "les pilotes accelerent"]
    p2 = ["sur la piste du hangar", "a travers la galaxie", "dans la matrice lan", "vers la ligne d arrivee"]
    p3 = ["pour decrocher la gloire", "avec une vitesse maximale", "sans aucun droit a l erreur", "sous les yeux du public"]
    sentences = []
    while len(sentences) < MULTIPLAYER_SENTENCES:
        s = f"{rng.choice(p1)} {rng.choice(p2)} {rng.choice(p3)}"
        if s not in sentences:
            sentences.append(s)
    return " ".join(sentences)


def cycle_difficulty(net, step=1):
    """(Hôte) Passe à la difficulté suivante (step=1) ou précédente (step=-1)."""
    current = net.difficulty if net.difficulty in LAN_DIFFICULTIES else "normal"
    idx = LAN_DIFFICULTIES.index(current)
    net.set_difficulty(LAN_DIFFICULTIES[(idx + step) % len(LAN_DIFFICULTIES)])


LAN_BONUS = [1000, 600, 400, 200]     # bonus de position pour le score (comme en solo)


def build_lan_results(players, words_count):
    """Tableau final LAN, identique chez tous les joueurs : les arrivés d'abord (du plus rapide au
    plus lent), puis les abandons. players : liste de (id, infos). Retourne une liste de dicts."""
    rows = []
    for pid, info in players:
        ft = info.get("finish_time")
        car_name, car_color = car_style(info.get("car", 0))
        rows.append({"id": pid, "name": info.get("name", "?"), "car": car_name, "color": car_color,
                     "time": ft, "abandon": ft is None, "wpm": 0.0, "score": 0})
    rows.sort(key=lambda r: (r["abandon"], r["time"] if r["time"] is not None else 0.0, r["name"]))
    rank = 0
    for row in rows:
        if not row["abandon"]:
            row["wpm"] = words_count / (max(row["time"], 0.01) / 60)
            row["score"] = int(row["wpm"] * 15) + (LAN_BONUS[rank] if rank < len(LAN_BONUS) else 200)
            rank += 1
    return rows


def wait_lan_finish(screen, font, net, clock, my_rank, words_count, snd_win=None, snd_lose=None):
    """Multijoueur, après ton arrivée :
    1. tu ne vois que ton rang ; toutes les touches sont désactivées (seule la fermeture de la fenêtre reste possible) ;
    2. quand tous les joueurs présents ont fini, le tableau final s'affiche chez tous ;
    3. l'hôte peut lancer « Rejouer » (nouvelle manche avec les joueurs présents) ; les autres ont « Retour au menu ».
    Retourne (action, id_du_vainqueur) ; action = "rematch", "menu" ou "quit"."""
    total = len(net.get_players())
    start_round = net.round

    # 1) attente : seul le rang est affiché, aucune commande n'est traitée
    while net.state != "finished":
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit", None
        if net.host_lost or net.kicked:
            return "menu", None
        screen.fill((10, 10, 25))
        rank_surf = font.render(f"Tu termines {my_rank}e sur {total}", True, GREEN if my_rank == 1 else WHITE)
        screen.blit(rank_surf, rank_surf.get_rect(center=(600, 330)))
        wait_surf = font.render("En attente des autres joueurs...", True, GRAY)
        screen.blit(wait_surf, wait_surf.get_rect(center=(600, 420)))
        # diagnostic : qui cette fenêtre attend encore (vu depuis ce PC)
        pending = [info.get("name", "?") for _, info in net.get_players()
                   if info.get("finish_time") is None and not info.get("gone")]
        diag = f"Attend : {', '.join(pending) if pending else '(personne)'}   |   état : {net.state}"
        diag_surf = font.render(diag[:90], True, (150, 150, 180))
        screen.blit(diag_surf, diag_surf.get_rect(center=(600, 480)))
        pygame.display.flip()

    # 2) tableau final, identique chez tous
    rows = build_lan_results(net.get_players(), words_count)
    winner_id = None if not rows or rows[0]["abandon"] else rows[0]["id"]
    winner_name = rows[0]["name"] if winner_id else None
    end_snd = snd_win if winner_id == net.my_id else snd_lose
    if winner_id and end_snd:
        end_snd.play()
    options = ["Rejouer", "Retour au Menu Principal"] if net.is_host else ["Retour au Menu Principal"]
    option_rects = [pygame.Rect(400, 520 + i * 60, 400, 48) for i in range(len(options))]
    selected = 0
    message, message_until = "", 0.0

    def activate(i):
        """Retourne l'action à effectuer, ou None si la revanche est refusée (pas assez de joueurs)."""
        nonlocal message, message_until
        if net.is_host and i == 0:
            if net.start_rematch():
                return "rematch"
            message, message_until = "Pas assez de joueurs connectés pour une nouvelle manche", time.time() + 3
            return None
        return "menu"

    while True:
        clock.tick(30)
        if net.round != start_round:           # l'hôte a lancé une nouvelle manche
            return "rematch", winner_id
        if net.host_lost or net.kicked:
            return "menu", winner_id
        mouse_pos = pygame.mouse.get_pos()

        screen.fill((10, 10, 25))
        if winner_id == net.my_id:
            title = "VICTOIRE !"
        elif winner_name:
            title = f"{winner_name} a gagné"
        else:
            title = "Aucun joueur n'est arrivé"
        title_surf = font.render(title, True, GREEN if winner_id == net.my_id else WHITE)
        screen.blit(title_surf, title_surf.get_rect(center=(600, 110)))

        header = font.render(f"{'POS':<5} {'PILOTE':<16} {'VOITURE':<16} {'TEMPS':<12} {'WPM':<10} {'SCORE':<8}",
                             True, (150, 150, 180))
        screen.blit(header, (120, 190))
        pygame.draw.line(screen, (50, 50, 80), (120, 225), (1080, 225), 2)
        rank_no = 0
        for i, row in enumerate(rows):
            if row["abandon"]:
                pos_str, time_str, wpm_str, score_str = "-", "Abandon", "-", "-"
            else:
                rank_no += 1
                pos_str = f"#{rank_no}"
                time_str = f"{row['time']:.2f}s"
                wpm_str = f"{row['wpm']:.1f}"
                score_str = f"{row['score']}"
            line = f"{pos_str:<5} {row['name'][:15]:<16} {row['car'][:15]:<16} {time_str:<12} {wpm_str:<10} {score_str:<8}"
            screen.blit(font.render(line, True, row["color"]), (120, 240 + i * 50))

        for i, label in enumerate(options):
            color = GREEN if i == selected else WHITE
            surf = font.render(("> " + label + " <") if i == selected else label, True, color)
            screen.blit(surf, surf.get_rect(center=option_rects[i].center))
        if message and time.time() < message_until:
            msg_surf = font.render(message, True, RED)
            screen.blit(msg_surf, msg_surf.get_rect(center=(600, 680)))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit", winner_id
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "menu", winner_id
                if event.key in (pygame.K_UP, pygame.K_DOWN) and len(options) > 1:
                    selected = (selected + (-1 if event.key == pygame.K_UP else 1)) % len(options)
                elif event.key == pygame.K_RETURN:
                    action = activate(selected)
                    if action:
                        return action, winner_id
            if event.type == pygame.MOUSEMOTION:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        action = activate(i)
                        if action:
                            return action, winner_id


def wait_for_go(screen, font, net, clock):
    """Multijoueur : attend que tous les joueurs aient choisi leur voiture, puis le signal
    de départ de l'hôte. L'hôte règle la difficulté pendant l'attente (← → ou clic).
    Retourne "go", "menu" ou "quit"."""
    net.set_ready()
    started = time.time()
    diff_rect = pygame.Rect(350, 480, 500, 40)
    while True:
        clock.tick(30)
        if net.host_lost or net.kicked:
            return "menu"
        if net.is_host:
            # départ quand tous sont prêts, ou après 60 s (un joueur inactif ne bloque pas les autres)
            if net.all_ready() or time.time() - started > 60:
                net.send_go()
                return "go"
        elif net.go:
            return "go"

        screen.fill((15, 15, 30))
        title = font.render("EN ATTENTE DES AUTRES JOUEURS...", True, WHITE)
        screen.blit(title, title.get_rect(center=(600, 200)))
        for i, (_, info) in enumerate(net.get_players()):
            ready = info["ready"]
            line = font.render(f"{info['name']} : {'Prêt' if ready else 'Choisit sa voiture...'}",
                               True, GREEN if ready else GRAY)
            screen.blit(line, line.get_rect(center=(600, 300 + i * 50)))

        diff_label = LAN_DIFFICULTY_LABELS.get(net.difficulty, "Normal")
        diff_line = font.render(f"Difficulté : {diff_label}", True, WHITE)
        screen.blit(diff_line, diff_line.get_rect(center=(600, 500)))
        hint_diff_text = "← → ou clic : changer la difficulté" if net.is_host else "Difficulté choisie par l'hôte"
        hint_diff = font.render(hint_diff_text, True, GRAY)
        screen.blit(hint_diff, hint_diff.get_rect(center=(600, 540)))

        hint = font.render("ECHAP : quitter la course", True, RED)
        screen.blit(hint, hint.get_rect(center=(600, 600)))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return "menu"
            if net.is_host and event.type == pygame.KEYDOWN and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                cycle_difficulty(net, 1 if event.key == pygame.K_RIGHT else -1)
            if (net.is_host and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                    and diff_rect.collidepoint(pygame.mouse.get_pos())):
                cycle_difficulty(net, 1)


def race(screen, font, data, network_manager=None):
    """Lance une course. Les sons d'effets sont coupés à la sortie, quelle qu'elle soit."""
    try:
        return _race_loop(screen, font, data, network_manager)
    finally:
        pygame.mixer.stop()


def _race_loop(screen, font, data, network_manager=None):
    pygame.mixer.init()
    snd_click = load_sound("assets/click.wav", get_volume(data, "click"))
    snd_error = load_sound("assets/error.wav", get_volume(data, "error"))
    fx_volume = get_volume(data, "race_fx")
    snd_countdown = load_fx("assets/countdown_beep.wav", fx_volume)
    snd_go = load_fx("assets/go_beep.wav", fx_volume)
    snd_victory = load_fx("assets/victory.wav", fx_volume)
    snd_defeat = load_fx("assets/defeat.wav", fx_volume)
    pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
    engine = EngineSound(get_volume(data, "engine"))
    trail = Trail()
    parallax = Parallax()
    error_until = 0.0          # retour visuel d'une faute : texte rouge et secousse
    shake_until = 0.0

    try:
        pygame.mixer.music.load(resource_path("assets/race_music.mp3"))
        pygame.mixer.music.set_volume(get_volume(data, "race_music"))
        pygame.mixer.music.play(-1)
    except (pygame.error, OSError) as e:
        print(f"Avertissement : musique de course indisponible ({e})")

    is_multiplayer = network_manager is not None
    level = data["level"]
    # fantôme : la meilleure course de ce niveau (solo seulement), rejouée en transparent
    ghost_track = []
    if not is_multiplayer and data.get("ghost", True):
        stored = data.get("ghosts", {}).get(str(level))
        ghost_track = stored["track"] if stored else []
    ghost_rec = []           # relevé de cette course : (temps, distance) toutes les secondes
    ghost_next = 1.0
    max_unlocked = data.get("unlocked_level", 1)
    
    # 3️⃣ Choix de la phrase (Générateur dynamique pour le multijoueur)
    text = generate_text(level) if not is_multiplayer else generate_multiplayer_text(network_manager.seed)
    typed = ""
    start_time = None
    end_time = None

    start_x = 100
    finish_x = start_x + (len(text) * CHAR_WIDTH)   # la ligne d'arrivée = fin du texte

    player_x = start_x
    ai_xs = [start_x, start_x, start_x]
    ai_speeds = get_ai_speeds(level, text)
    ai_finished = [False, False, False]
    ai_times = [0.0, 0.0, 0.0]
    ai_car_names = ["Bot 1 (Orange)", "Bot 2 (Violet)", "Bot 3 (Jaune)"]

    garage = GARAGE

    car_idx = data.get("selected_car_index", 0)
    if car_idx >= len(garage): car_idx = 0

    camera_x = 0
    clock = pygame.time.Clock()
    paused = False
    pause_selected = 0
    # En LAN, "Recommencer" est retiré : relancer seul désynchroniserait les joueurs
    pause_options = ["Continuer", "Quitter la course"] if is_multiplayer else ["Continuer", "Recommencer", "Quitter la course"]
    # En LAN, la course ne s'arrête pas pour les autres : ce n'est pas une vraie pause
    pause_title, pause_subtitle = ("MENU", "La course continue pendant ce menu") if is_multiplayer else ("PAUSE", None)
    running = True
    game_over = False
    winner = None
    leaderboard = []

    selecting_car = True
    while selecting_car:
        clock.tick(60)
        screen.fill((15, 15, 30))
        mouse_pos = pygame.mouse.get_pos()

        title_img = font.render("--- GARAGE : CHOISIS TA VOITURE ---", True, WHITE)
        screen.blit(title_img, title_img.get_rect(center=(600, 150)))

        current_car = garage[car_idx]
        is_unlocked = max_unlocked >= current_car["req_level"] or is_multiplayer

        name_color = current_car["color"] if is_unlocked else GRAY
        name_img = font.render(f"<  {current_car['name']}  >", True, name_color)
        screen.blit(name_img, name_img.get_rect(center=(600, 270)))

        draw_unique_car(screen, 540, 350, current_car["name"], current_car["color"], 0.0)

        speed_img = font.render(f"Vitesse maximale : {current_car['max_speed']} (Boost)", True, (200, 200, 255))
        screen.blit(speed_img, speed_img.get_rect(center=(600, 490)))

        btn_confirm_rect = pygame.Rect(400, 540, 400, 45)
        is_btn_hovered = btn_confirm_rect.collidepoint(mouse_pos)

        if is_unlocked:
            status_img = font.render("[ CLIQUEZ ICI POUR VALIDER ]" if is_btn_hovered else "DISPONIBLE - Appuyez sur ENTRER", True, GREEN)
        else:
            status_img = font.render(f"🔒 REQUIS : NIVEAU {current_car['req_level']} (Ton max : {max_unlocked})", True, RED)
        screen.blit(status_img, status_img.get_rect(center=(600, 550)))

        left_arrow_rect = pygame.Rect(350, 250, 50, 40)
        right_arrow_rect = pygame.Rect(750, 250, 50, 40)

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT: return "quit", data
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if left_arrow_rect.collidepoint(mouse_pos): car_idx = (car_idx - 1) % len(garage)
                elif right_arrow_rect.collidepoint(mouse_pos): car_idx = (car_idx + 1) % len(garage)
                elif btn_confirm_rect.collidepoint(mouse_pos) and is_unlocked:
                    data["selected_car_index"] = car_idx
                    selecting_car = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: return "menu", data
                if event.key == pygame.K_LEFT: car_idx = (car_idx - 1) % len(garage)
                if event.key == pygame.K_RIGHT: car_idx = (car_idx + 1) % len(garage)
                if event.key == pygame.K_RETURN and is_unlocked:
                    data["selected_car_index"] = car_idx
                    selecting_car = False

    if is_multiplayer:
        network_manager.set_car(car_idx)
        wait_result = wait_for_go(screen, font, network_manager, clock)
        if wait_result != "go":
            pygame.mixer.music.stop()
            return wait_result, data

    if is_multiplayer:
        # texte et ligne d'arrivée selon la difficulté réglée par l'hôte (connue au départ)
        text = generate_multiplayer_text(network_manager.seed, network_manager.difficulty)
        finish_x = start_x + (len(text) * CHAR_WIDTH)

    countdown_numbers = ["3", "2", "1", "GO !"]
    for step in countdown_numbers:
        sound = snd_go if step == "GO !" else snd_countdown
        if sound:
            sound.play()
        screen.fill((10, 10, 25))
        pygame.draw.rect(screen, (30, 30, 38), (0, 270, 1200, 360))
        
        if is_multiplayer:
            for index, (_, opp) in enumerate(network_manager.get_opponents()):
                opp_name, opp_color = car_style(opp.get("car", 0))
                draw_unique_car(screen, start_x, 290 + index * 80, opp_name, opp_color, 0.0)
        else:
            for i in range(3):
                draw_unique_car(screen, start_x, 290 + i * 80, ai_car_names[i], AI_COLORS[i], 0.0)
        draw_unique_car(screen, start_x, 530, garage[car_idx]["name"], garage[car_idx]["color"], 0.0)
        
        cnt_color = GREEN if step == "GO !" else RED
        flash = pygame.Surface((240, 240), pygame.SRCALPHA)
        pygame.draw.circle(flash, (cnt_color[0], cnt_color[1], cnt_color[2], 70), (120, 120), 100)
        screen.blit(flash, (480, 30))
        cnt_surface = font.render(step, True, cnt_color)
        screen.blit(cnt_surface, cnt_surface.get_rect(center=(600, 150)))
        
        pygame.display.flip()
        if not wait_ms(1000):
            pygame.mixer.music.stop()
            return "quit", data

    player_speed = 0.0
    max_speed = garage[car_idx]["max_speed"]
    engine.start()
    words_count = len(text.split())
    start_time = time.time()
    last_frame = start_time
    key_times = deque(maxlen=PACE_WINDOW)   # instants des dernières lettres correctes
    paused_total = 0.0      # temps cumulé passé en pause (solo uniquement)
    pause_began = None
    final_elapsed = 0.0
    opp_display = {}        # LAN : progression affichée (lissée) de chaque adversaire
    rank_title_font = pygame.font.SysFont("Arial", 26, bold=True)
    rank_row_font = pygame.font.SysFont("Arial", 20, bold=True)

    def active_elapsed(now):
        """Temps de course écoulé, pauses déduites."""
        ongoing = (now - pause_began) if pause_began is not None else 0.0
        return now - start_time - paused_total - ongoing

    # ==========================================================
    # BOUCLE DE COURSE PRINCIPALE
    # ==========================================================
    while running:
        clock.tick(60)

        # LAN : si l'hôte quitte ou nous retire pendant la course, on le dit et on revient au menu
        if is_multiplayer and not game_over and (network_manager.host_lost or network_manager.kicked):
            pygame.mixer.music.stop()
            if not show_message(screen, font, "Connexion perdue avec l'hôte"):
                return "quit", data
            return "menu", data

        now = time.time()
        frame_step = min(0.05, max(0.0, now - last_frame)) * 60.0   # 1.0 = une image à 60 images/s
        last_frame = now

        current_elapsed = 0.0
        if start_time is not None:
            current_elapsed = final_elapsed if end_time is not None else active_elapsed(now)

        # En LAN, la voiture continue d'avancer même avec le menu ouvert (la course ne s'arrête pas)
        if (not paused or is_multiplayer) and not game_over:
            # 1️⃣ PHYSIQUE : la voiture accélère à chaque lettre correcte et ralentit peu à peu (voir update_car)
            player_x, player_speed = update_car(player_x, player_speed, len(typed), start_x, finish_x, frame_step)

            if not is_multiplayer:
                if start_time is not None:
                    for i in range(3):
                        if not ai_finished[i]:
                            # Position des bots calculée avec le temps écoulé (et non image par image) :
                            # leur vitesse en WPM reste la même quel que soit le nombre d'images/s du PC.
                            px_per_second = ai_speeds[i] * 60
                            ai_xs[i] = min(finish_x, start_x + px_per_second * current_elapsed)
                            if ai_xs[i] >= finish_x:
                                ai_finished[i] = True
                                ai_times[i] = (finish_x - start_x) / px_per_second
                                if winner is None and len(typed) < len(text):
                                    winner = f"Bot {i+1}"
            else:
                # Envoi régulier de l'avancement calculé sur la vraie position fluide x
                total_dist = finish_x - start_x
                real_progress = min(1.0, (player_x - start_x) / total_dist) if total_dist > 0 else 0.0
                network_manager.send_update(real_progress, typed=len(typed) / max(1, len(text)))

            # Condition de fin de course autonome basée sur le texte tapé
            if len(typed) == len(text) and not game_over:
                end_time = time.time()
                game_over = True
                player_x = finish_x   # la voiture franchit la ligne d'arrivée
                engine.stop()
                pygame.mixer.music.stop()

                p_time = active_elapsed(end_time)
                final_elapsed = p_time
                p_wpm = words_count / (p_time / 60) if p_time > 0 else 0
                if not is_multiplayer:
                    save_best_ghost(data, level, p_time, ghost_rec + [(p_time, finish_x - start_x)])
                data["best_wpm"] = max(data["best_wpm"], p_wpm)

                if is_multiplayer:
                    network_manager.send_update(1.0, finish_time=p_time, typed=1.0)
                    # LAN : on quitte la piste ; le rang est exact (les arrivés déjà passés devant sont connus)
                    my_rank = 1 + sum(1 for _, info in network_manager.get_opponents()
                                      if info.get("finish_time") is not None)
                    action, winner_id = wait_lan_finish(screen, font, network_manager, clock, my_rank, words_count,
                                                        snd_victory, snd_defeat)
                    if winner_id == network_manager.my_id:
                        data["races_won"] = data.get("races_won", 0) + 1
                    if action == "quit":
                        pygame.mixer.music.stop()
                    return action, data

                raw_results = [
                    {"name": "Moi (Joueur)", "time": p_time, "wpm": p_wpm, "color": garage[car_idx]["color"], "finished": True}
                ]

                if not is_multiplayer:
                    for i in range(3):
                        # temps exact auquel le bot franchit la ligne (vitesse constante)
                        b_time = (finish_x - start_x) / (ai_speeds[i] * 60)
                        b_wpm = words_count / (b_time / 60) if b_time > 0 else 0
                        raw_results.append({
                            "name": f"Bot {i+1}", "time": b_time, "wpm": b_wpm, "color": AI_COLORS[i], "finished": ai_finished[i]
                        })
                leaderboard = sorted(raw_results, key=lambda k: k['time'])
                winner = leaderboard[0]["name"]
                end_snd = snd_victory if winner == "Moi (Joueur)" else snd_defeat
                if end_snd:
                    end_snd.play()

                for pos, runner in enumerate(leaderboard):
                    bonus_position = 1000 if pos == 0 else (600 if pos == 1 else (400 if pos == 2 else 200))
                    runner["score"] = int((runner["wpm"] * 15) + bonus_position)

        camera_target = player_x - 350
        camera_x += (camera_target - camera_x) * 0.1

        # --- RENDU DE L'ÉCRAN ---
        screen.fill((10, 10, 25))
        parallax.draw(screen, camera_x)
        pygame.draw.rect(screen, (30, 30, 38), (0, 270, 1200, 360))

        start_line = int(camera_x // 120) * 120
        for i in range(start_line, start_line + 1440, 120):
            for lane in range(1, 4):
                pygame.draw.line(screen, (200, 200, 200), (i - camera_x, 270 + lane*80), (i - camera_x + 60, 270 + lane*80), 3)

        box_x, box_y, box_w, box_h = 50, 100, 1100, 60
        pygame.draw.rect(screen, (15, 15, 30), (box_x, box_y, box_w, box_h), border_radius=8)
        pygame.draw.rect(screen, BLUE, (box_x, box_y, box_w, box_h), width=2, border_radius=8)

        text_surface = pygame.Surface((box_w - 40, box_h), pygame.SRCALPHA)
        cursor_offset_x = font.size(typed)[0]

        scroll_x = 0
        if cursor_offset_x > 500: scroll_x = 500 - cursor_offset_x

        draw_typed_text(text_surface, font, text, typed, scroll_x, 15, time.time() < error_until)

        screen.blit(text_surface, (box_x + 20, box_y))

        if is_multiplayer:
            opponents = network_manager.get_opponents()
            for stale in [pid for pid in opp_display if pid not in dict(opponents)]:
                del opp_display[stale]
            for index, (p_id, p_info) in enumerate(opponents):
                target_progress = p_info.get("progress", 0.0)
                opp_progress = opp_display.get(p_id, 0.0)
                opp_progress += (target_progress - opp_progress) * 0.25   # 20 mises à jour/s -> mouvement fluide
                if abs(target_progress - opp_progress) < 0.0005:
                    opp_progress = target_progress
                opp_display[p_id] = opp_progress
                total_distance = finish_x - start_x
                opp_x_global = start_x + (opp_progress * total_distance)
                ax_screen = opp_x_global - camera_x

                ay = 290 + index * 80
                opp_name, opp_color = car_style(p_info.get("car", 0))
                draw_unique_car(screen, ax_screen, ay, opp_name, opp_color, 15.0 if start_time else 0.0)

                img_name = font.render(p_info["name"], True, WHITE)
                screen.blit(img_name, (ax_screen, ay - 20))
        else:
            for i in range(3):
                ay = 290 + i * 80
                ax_screen = ai_xs[i] - camera_x
                draw_unique_car(screen, ax_screen, ay, ai_car_names[i], AI_COLORS[i], ai_speeds[i] * 1.5 if start_time else 0.0)

        py = 530
        cx_screen = player_x - camera_x
        speed_ratio = min(1.0, player_speed / max_speed) if max_speed else 0.0
        car_moving = (not paused) and (not game_over) and start_time is not None
        if car_moving and not is_multiplayer and current_elapsed >= ghost_next:
            ghost_rec.append((current_elapsed, player_x - start_x))
            ghost_next += 1.0
        engine.update(speed_ratio if car_moving else 0.0)
        shake = random.uniform(-3, 3) if time.time() < shake_until else 0.0
        if car_moving:
            trail.push(cx_screen)
        draw_speed_streaks(screen, speed_ratio if car_moving else 0.0, 270, 630, 1200)
        if ghost_track and start_time is not None:
            draw_ghost(screen, start_x + ghost_distance(ghost_track, current_elapsed) - camera_x, py)
        trail.draw(screen, py, 85, 32, garage[car_idx]["color"], speed_ratio if car_moving else 0.0)
        draw_unique_car(screen, cx_screen + shake, py, garage[car_idx]["name"], garage[car_idx]["color"], player_speed)

        pygame.draw.rect(screen, (10, 10, 20), (0, 0, 1200, 65))
        calculated_wpm = 0
        if start_time is not None:
            elapsed = max(0.1, current_elapsed)
            calculated_wpm = len(typed.split()) / (elapsed / 60)

        mode_title = f"NIVEAU: {level}/25" if not is_multiplayer else "MODE: LAN MULTI"
        hud_text = font.render(f"{mode_title}  |  TEMPS: {current_elapsed:.1f}s  |  VITESSE: {calculated_wpm:.0f} WPM", True, (255, 255, 255))
        screen.blit(hud_text, (30, 18))

        if not game_over:
            live_entries = [{"name": "Toi", "color": garage[car_idx]["color"], "me": True, "finish_time": None,
                             "progress": len(typed) / max(1, len(text))}]
            if is_multiplayer:
                for _, p_info in network_manager.get_opponents():
                    live_entries.append({"name": p_info["name"], "color": car_style(p_info.get("car", 0))[1], "me": False,
                                         "finish_time": p_info.get("finish_time"),
                                         "progress": p_info.get("typed", p_info.get("progress", 0.0))})
            else:
                for i in range(3):
                    live_entries.append({"name": f"Bot {i+1}", "color": AI_COLORS[i], "me": False,
                                         "finish_time": ai_times[i] if ai_finished[i] else None,
                                         "progress": max(0.0, (ai_xs[i] - start_x) / (finish_x - start_x))})
            draw_live_ranking(screen, rank_title_font, rank_row_font, build_live_ranking(live_entries))

        if game_over and len(leaderboard) > 0:
            overlay = pygame.Surface((1200, 800), pygame.SRCALPHA)
            overlay.fill((10, 10, 25, 240))
            screen.blit(overlay, (0, 0))

            title_msg = "🏆 VICTOIRE !" if winner == "Moi (Joueur)" else f"🏁 FIN DE LA COURSE ({winner} a gagné)"
            title_color = (0, 255, 150) if winner == "Moi (Joueur)" else (255, 70, 70)
            img_title = font.render(title_msg, True, title_color)
            screen.blit(img_title, img_title.get_rect(center=(600, 120)))

            header_txt = font.render(f"{'POS':<6} {'PILOTE':<22} {'VITESSE':<14} {'TEMPS':<12} {'SCORE':<10}", True, (150, 150, 180))
            screen.blit(header_txt, (150, 220))
            pygame.draw.line(screen, (50, 50, 80), (150, 255), (1050, 255), 2)

            for pos, runner in enumerate(leaderboard):
                pos_str = f"#{pos + 1}"
                name_str = runner["name"]
                wpm_str = f"{runner['wpm']:.1f} WPM"
                time_str = f"{runner['time']:.2f}s"
                score_str = f"{runner['score']} pts"

                line_text = f"{pos_str:<6} {name_str:<22} {wpm_str:<14} {time_str:<12} {score_str:<10}"
                img_line = font.render(line_text, True, runner["color"])
                screen.blit(img_line, (150, 280 + pos * 55))

            img_next = font.render("Appuyez sur [ENTRER] pour continuer", True, GREEN)
            screen.blit(img_next, img_next.get_rect(center=(600, 620)))

        if paused:
            draw_pause_menu(screen, font, pause_selected, pause_options, pause_title, pause_subtitle)

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.mixer.music.stop()
                return "quit", data

            if event.type == pygame.KEYDOWN:
                if game_over:
                    if event.key == pygame.K_RETURN:
                        player_won = (winner == "Moi (Joueur)")
                        if player_won:
                            data["races_won"] = data.get("races_won", 0) + 1

                        choix = show_victory_popup(screen, font, level, player_won)
                        if choix == "next":
                            if data["level"] < 25: data["level"] += 1
                            if data["level"] > data.get("unlocked_level", 1):
                                data["unlocked_level"] = data["level"]
                            return "play_selected", data
                        elif choix == "retry":
                            return "retry", data
                        elif choix == "menu":
                            if player_won and level == data.get("unlocked_level", 1) and data["unlocked_level"] < 25:
                                data["unlocked_level"] += 1
                            return "menu", data
                    continue

                if event.key == pygame.K_ESCAPE:
                    paused = not paused
                    pause_selected = 0
                    if not is_multiplayer:   # solo : le temps passé en pause n'est pas compté
                        if paused:
                            pause_began = time.time()
                        elif pause_began is not None:
                            paused_total += time.time() - pause_began
                            pause_began = None
                    continue

                if paused:
                    if event.key == pygame.K_UP: pause_selected = (pause_selected - 1) % len(pause_options)
                    elif event.key == pygame.K_DOWN: pause_selected = (pause_selected + 1) % len(pause_options)
                    elif event.key == pygame.K_RETURN:
                        pause_choice = pause_options[pause_selected]
                        if pause_choice == "Continuer":
                            paused = False
                            if pause_began is not None:
                                paused_total += time.time() - pause_began
                                pause_began = None
                        elif pause_choice == "Recommencer":
                            pygame.mixer.music.stop()
                            return "retry", data
                        elif pause_choice == "Quitter la course":
                            pygame.mixer.music.stop()
                            return "menu", data
                    continue

                if event.key != pygame.K_BACKSPACE:
                    char = event.unicode
                    if char:
                        if len(typed) < len(text) and char == text[len(typed)]:
                            typed += char
                            key_times.append(time.time())
                            lag = (start_x + len(typed) * CHAR_WIDTH) - player_x
                            player_speed = boost_speed(player_speed, max_speed, typing_pace_speed(key_times, time.time()), lag)
                            if snd_click: snd_click.play()
                        else:
                            player_speed *= ERROR_SLOWDOWN
                            error_until = time.time() + 0.25
                            shake_until = time.time() + 0.25
                            if snd_error: snd_error.play()
import pygame
import random
import math
from ui import draw_text, menu_list, draw_glow, WHITE, GREEN, GRAY, RED, BLUE
from levels import get_bot_wpms
from network import get_local_ip, NetworkManager, LanScanner, GAME_PORT, MAX_PLAYERS
from save import save, get_volume
import time
import ipaddress
from utils import resource_path

# Version affichée dans le coin du menu principal
GAME_VERSION_TEXT = "version v1.2.0"

# Liste globale pour stocker les étoiles du menu principal
menu_stars = [{"x": random.randint(0, 1200), "y": random.randint(0, 700), "speed": random.uniform(0.5, 2.5)} for _ in range(40)]


def draw_animated_background(screen):
    """ Dessine un fond d'espace dynamique et fun avec des étoiles qui bougent """
    screen.fill((15, 10, 35))  # Fond violet/bleu nuit typé arcade

    for star in menu_stars:
        # Fait défiler les étoiles vers la gauche
        star["x"] -= star["speed"]
        if star["x"] < 0:
            star["x"] = 1200
            star["y"] = random.randint(0, 700)

        # Dessine l'étoile avec une lueur douce (bleutée ou blanche)
        color = (200, 220, 255) if star["speed"] > 1.5 else (100, 100, 180)
        pygame.draw.circle(screen, color, (int(star["x"]), int(star["y"])), random.randint(1, 3))


def fade_out(screen, clock, duration=0.2):
    """Fondu vers le noir de l'écran actuel, avant d'ouvrir un autre écran."""
    snap = screen.copy()
    veil = pygame.Surface((1200, 800))
    veil.fill((0, 0, 0))
    start = time.time()
    while True:
        t = (time.time() - start) / duration
        if t >= 1:
            break
        screen.blit(snap, (0, 0))
        veil.set_alpha(int(255 * t))
        screen.blit(veil, (0, 0))
        pygame.display.flip()
        clock.tick(60)


def draw_fade_in(screen, end_time, duration=0.2):
    """Fondu depuis le noir, à dessiner par-dessus l'écran pendant `duration` s après un retour au menu."""
    remaining = end_time - time.time()
    if remaining <= 0:
        return
    veil = pygame.Surface((1200, 800))
    veil.fill((0, 0, 0))
    veil.set_alpha(int(255 * min(1.0, remaining / duration)))
    screen.blit(veil, (0, 0))


def show_lobby_host(screen, font):
    """ Salon de l'hôte : le salon est annoncé automatiquement sur le réseau local.
    Retourne ("play_network", net_manager), ("menu", None) ou ("quit", None). """
    my_ip = get_local_ip()
    net = NetworkManager(is_host=True, host_ip=my_ip)
    message = ""
    message_until = 0.0
    clock = pygame.time.Clock()

    while True:
        clock.tick(30)
        draw_animated_background(screen)

        title = font.render("--- SALON MULTIJOUEUR (HÔTE) ---", True, BLUE)
        screen.blit(title, title.get_rect(center=(600, 90)))

        if net.error:
            err = font.render("Impossible d'ouvrir le salon (port réseau déjà utilisé ?)", True, RED)
            screen.blit(err, err.get_rect(center=(600, 300)))
        else:
            info = font.render("Votre salon est visible automatiquement sur le réseau local", True, GREEN)
            screen.blit(info, info.get_rect(center=(600, 170)))
            ip_txt = font.render(f"(Secours : IP à saisir manuellement = {my_ip})", True, GRAY)
            screen.blit(ip_txt, ip_txt.get_rect(center=(600, 215)))

            players = net.get_players()
            head = font.render(f"Joueurs connectés : {len(players)}/{MAX_PLAYERS}", True, WHITE)
            screen.blit(head, head.get_rect(center=(600, 290)))
            for i, (_, p) in enumerate(players):
                label = p["name"] + ("  (hôte)" if p["is_host"] else "")
                line = font.render(label, True, GREEN if p["is_host"] else WHITE)
                screen.blit(line, line.get_rect(center=(600, 345 + i * 45)))

            if len(players) >= 2:
                btn_start = font.render("[ ENTRER ] pour lancer la course !", True, GREEN)
            else:
                btn_start = font.render("En attente d'au moins un autre joueur...", True, GRAY)
            screen.blit(btn_start, btn_start.get_rect(center=(600, 570)))

        if message and time.time() < message_until:
            msg = font.render(message, True, RED)
            screen.blit(msg, msg.get_rect(center=(600, 520)))

        btn_back = font.render("[ ECHAP ] Retour", True, RED)
        screen.blit(btn_back, btn_back.get_rect(center=(600, 640)))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                net.stop()
                return "quit", None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    net.stop()
                    return "menu", None
                if event.key == pygame.K_RETURN and not net.error:
                    if net.start_race():
                        return "play_network", net
                    message = "Il faut au moins 2 joueurs pour lancer la course"
                    message_until = time.time() + 3


def ask_ip_manual(screen, font):
    """ Saisie manuelle de l'IP de l'hôte (solution de secours).
    Retourne l'IP (str), None (retour) ou "quit". """
    input_ip = ""
    message = ""
    clock = pygame.time.Clock()
    while True:
        clock.tick(30)
        draw_animated_background(screen)

        title = font.render("SAISIR L'ADRESSE IP DE L'HÔTE", True, BLUE)
        screen.blit(title, title.get_rect(center=(600, 150)))

        pygame.draw.rect(screen, (30, 30, 60), (400, 310, 400, 50), border_radius=5)
        pygame.draw.rect(screen, GREEN, (400, 310, 400, 50), width=2, border_radius=5)
        ip_surface = font.render(input_ip + "|", True, GREEN)
        screen.blit(ip_surface, ip_surface.get_rect(center=(600, 335)))

        if message:
            msg = font.render(message, True, RED)
            screen.blit(msg, msg.get_rect(center=(600, 400)))

        help_txt = font.render("Pressez [ ENTRER ] pour valider ou [ ECHAP ]", True, GRAY)
        screen.blit(help_txt, help_txt.get_rect(center=(600, 480)))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                elif event.key == pygame.K_BACKSPACE:
                    input_ip = input_ip[:-1]
                elif event.key == pygame.K_RETURN:
                    try:
                        ipaddress.IPv4Address(input_ip.strip())
                        return input_ip.strip()
                    except ValueError:
                        message = "Adresse IP invalide"
                elif event.unicode and event.unicode in "0123456789." and len(input_ip) < 15:
                    input_ip += event.unicode
                    message = ""


JOIN_ERRORS = {
    "full": "Ce salon est complet",
    "busy": "La partie a déjà commencé",
    "timeout": "Aucune réponse de l'hôte",
    "bind": "Impossible d'ouvrir le réseau",
}


def join_lobby(screen, font, ip, port=GAME_PORT):
    """ Rejoint le salon d'un hôte et attend son lancement.
    Retourne ("ok", net_manager), ("quit", None), ("back", None) ou ("error", message). """
    net = NetworkManager(is_host=False, host_ip=ip, port=port)
    clock = pygame.time.Clock()

    while True:
        clock.tick(30)

        if net.error:
            net.stop()
            return "error", JOIN_ERRORS.get(net.error, "Connexion impossible")
        if net.joined and net.race_started:
            return "ok", net
        if net.joined and (net.host_lost or net.kicked):
            net.stop()
            return "error", "Connexion perdue avec l'hôte"

        draw_animated_background(screen)
        title = font.render("SALON LAN", True, BLUE)
        screen.blit(title, title.get_rect(center=(600, 100)))

        if not net.joined:
            dots = "." * (int(time.time() * 2) % 4)
            txt = font.render(f"Connexion à {ip}{dots}", True, WHITE)
            screen.blit(txt, txt.get_rect(center=(600, 300)))
        else:
            head = font.render("Vous êtes dans le salon. Joueurs :", True, GREEN)
            screen.blit(head, head.get_rect(center=(600, 200)))
            for i, (pid, p) in enumerate(net.get_players()):
                label = p["name"] + ("  (hôte)" if p["is_host"] else "") + ("  (vous)" if pid == net.my_id else "")
                line = font.render(label, True, GREEN if p["is_host"] else WHITE)
                screen.blit(line, line.get_rect(center=(600, 270 + i * 45)))
            wait_txt = font.render("En attente du lancement par l'hôte...", True, GRAY)
            screen.blit(wait_txt, wait_txt.get_rect(center=(600, 520)))

        back_txt = font.render("[ ECHAP ] Quitter le salon", True, RED)
        screen.blit(back_txt, back_txt.get_rect(center=(600, 620)))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                net.stop()
                return "quit", None
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                net.stop()
                return "back", None


def show_lobby_client(screen, font):
    """ Recherche automatique des salons LAN : plus besoin de saisir d'adresse IP.
    Retourne ("play_network", net_manager), ("menu", None) ou ("quit", None). """
    scanner = LanScanner()
    selected = 0
    status = ""
    status_until = 0.0
    clock = pygame.time.Clock()

    def attempt(ip, port):
        """ Tente de rejoindre ; retourne le tuple final à renvoyer, ou None pour rester sur la liste. """
        nonlocal status, status_until
        kind, value = join_lobby(screen, font, ip, port)
        if kind == "ok":
            scanner.stop()
            return "play_network", value
        if kind == "quit":
            scanner.stop()
            return "quit", None
        if kind == "error":
            status = value
            status_until = time.time() + 4
        return None

    while True:
        clock.tick(30)
        mouse_pos = pygame.mouse.get_pos()
        hosts = scanner.get_hosts()[:6]
        selected = min(selected, max(0, len(hosts) - 1))

        draw_animated_background(screen)
        title = font.render("REJOINDRE UNE PARTIE LAN", True, BLUE)
        screen.blit(title, title.get_rect(center=(600, 100)))

        rects = []
        if scanner.error:
            err = font.render("Recherche impossible (port réseau déjà utilisé ?)", True, RED)
            screen.blit(err, err.get_rect(center=(600, 300)))
        elif not hosts:
            dots = "." * (int(time.time() * 2) % 4)
            txt = font.render(f"Recherche de parties sur le réseau local{dots}", True, WHITE)
            screen.blit(txt, txt.get_rect(center=(600, 300)))
        else:
            sub = font.render("Parties trouvées :", True, GREEN)
            screen.blit(sub, sub.get_rect(center=(600, 180)))
            labels = [f"{h['name']}  ({h['ip']})   {h['players']}/{h['max']}" for h in hosts]
            rects = menu_list(screen, font, labels, selected, (), 250, 240, 55)

        if status and time.time() < status_until:
            st = font.render(status, True, RED)
            screen.blit(st, st.get_rect(center=(600, 570)))

        help_txt = font.render("ENTRER : rejoindre   I : saisir une IP   ECHAP : retour", True, GRAY)
        screen.blit(help_txt, help_txt.get_rect(center=(600, 650)))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                scanner.stop()
                return "quit", None

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    scanner.stop()
                    return "menu", None
                elif event.key == pygame.K_UP and hosts:
                    selected = (selected - 1) % len(hosts)
                elif event.key == pygame.K_DOWN and hosts:
                    selected = (selected + 1) % len(hosts)
                elif event.key == pygame.K_RETURN and hosts:
                    result = attempt(hosts[selected]["ip"], hosts[selected]["port"])
                    if result:
                        return result
                elif event.key == pygame.K_i:
                    ip = ask_ip_manual(screen, font)
                    if ip == "quit":
                        scanner.stop()
                        return "quit", None
                    if ip:
                        result = attempt(ip, GAME_PORT)
                        if result:
                            return result

            if event.type == pygame.MOUSEMOTION:
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i
                        result = attempt(hosts[i]["ip"], hosts[i]["port"])
                        if result:
                            return result
                        break


def show_records(screen, font, data):
    small = pygame.font.SysFont("Arial", 20)
    ghosts = data.get("ghosts", {}) if isinstance(data.get("ghosts"), dict) else {}
    running = True
    while running:
        screen.fill((10, 10, 30))
        mouse_pos = pygame.mouse.get_pos()

        draw_text(screen, "RECORDS HISTORIQUES", font, 300, 60, GREEN)
        draw_text(screen, f"Meilleur Rythme: {data.get('best_wpm', 0):.1f} WPM", font, 300, 140)
        draw_text(screen, f"Courses remportees: {data.get('races_won', 0)}", font, 300, 190)
        draw_text(screen, f"Niveau Max Atteint: {data.get('unlocked_level', 1)}/25", font, 300, 240)

        draw_text(screen, "Meilleurs temps par niveau (solo)", font, 300, 300, BLUE)
        for i in range(25):
            lvl_num = i + 1
            col_x = 150 + (i // 5) * 200   # 5 colonnes de 200 px, une par tranche de 5 niveaux
            row_y = 350 + (i % 5) * 40
            stored = ghosts.get(str(lvl_num))
            value = f"{stored['time']:.2f} s" if stored else "—"
            color = WHITE if stored else GRAY
            screen.blit(small.render(f"Niveau {lvl_num:>2} : {value}", True, color), (col_x, row_y))

        back_rect = pygame.Rect(300, 690, 400, 40)
        is_hovered = back_rect.collidepoint(mouse_pos)
        text_color = GREEN if is_hovered else GRAY
        txt_back = "[ Cliquer ou ECHAP pour revenir ]" if is_hovered else "Presser ECHAP pour revenir"
        draw_text(screen, txt_back, font, 300, 690, text_color)

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_rect.collidepoint(mouse_pos):
                    running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False


def show_help(screen, font):
    small = pygame.font.SysFont("Arial", 22)     # texte d'aide plus petit pour tenir à l'écran
    lines = [
        ("h", "MENUS ET OPTIONS"),
        ("t", "Flèches Haut / Bas : naviguer dans les menus"),
        ("t", "Flèches Gauche / Droite : régler un volume (Options) ou choisir un niveau"),
        ("t", "ENTRER : valider un choix   |   ESPACE : passer l'introduction"),
        ("t", "ECHAP : revenir en arrière / quitter un écran"),
        ("h", "COURSE"),
        ("t", "Tapez le texte affiché, lettre par lettre"),
        ("t", "Une faute ralentit la voiture"),
        ("t", "ECHAP : menu pause (solo) ; en LAN, le menu s'ouvre sans arrêter la course"),
        ("h", "MULTIJOUEUR (LAN)"),
        ("t", "L'hôte choisit la difficulté avec ← → ou un clic sur la ligne Difficulté"),
        ("t", "En fin de course, l'hôte peut choisir « Rejouer » ; les autres ont « Retour au menu »"),
    ]

    running = True
    while running:
        screen.fill((10, 10, 30))
        mouse_pos = pygame.mouse.get_pos()

        draw_text(screen, "COMMANDES ET RÉGLAGES", font, 350, 80, BLUE)

        y = 150
        for kind, text in lines:
            if kind == "h":
                y += 12
                draw_text(screen, text, small, 150, y, GREEN)
                y += 36
            else:
                draw_text(screen, text, small, 150, y, WHITE)
                y += 34

        back_rect = pygame.Rect(400, 720, 400, 40)
        is_hovered = back_rect.collidepoint(mouse_pos)
        text_color = GREEN if is_hovered else GRAY
        txt_back = "[ Cliquer ou ECHAP pour revenir ]" if is_hovered else "Presser ECHAP pour revenir"
        draw_text(screen, txt_back, font, 400, 720, text_color)

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_rect.collidepoint(mouse_pos):
                    running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False


def show_objective(screen, font):
    running = True
    while running:
        screen.fill((10, 10, 30))
        mouse_pos = pygame.mouse.get_pos()

        draw_text(screen, "BUT DU JEU", font, 500, 80, BLUE)

        goal_text1 = "Le but est de taper le plus rapidement et précisément possible"
        goal_text2 = "les mots affichés à l'écran afin de propulser votre bolide"
        goal_text3 = "vers la ligne d'arrivée et coiffer vos adversaires au poteau !"

        draw_text(screen, goal_text1, font, 180, 200, WHITE)
        draw_text(screen, goal_text2, font, 180, 240, WHITE)
        draw_text(screen, goal_text3, font, 180, 280, WHITE)

        draw_text(screen, "Astuce :", font, 180, 380, GREEN)
        pygame.draw.line(screen, GREEN, (180, 415), (280, 415), 2)

        tip_text1 = "Pour espérer décrocher la première place, entraînez-vous à environ 45 WPM"
        tip_text2 = "sur les niveaux 1 à 15, puis progressez jusqu'à 60 WPM au niveau 25."
        tip_text3 = ""

        draw_text(screen, tip_text1, font, 180, 430, GRAY)
        draw_text(screen, tip_text2, font, 180, 470, GRAY)
        draw_text(screen, tip_text3, font, 180, 510, GRAY)

        back_rect = pygame.Rect(430, 600, 400, 40)
        is_hovered = back_rect.collidepoint(mouse_pos)
        text_color = GREEN if is_hovered else GRAY
        txt_back = "[ Cliquer ou ECHAP pour revenir ]" if is_hovered else "Presser ECHAP pour revenir"
        draw_text(screen, txt_back, font, 430, 600, text_color)

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_rect.collidepoint(mouse_pos):
                    running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False


# Couleur de chaque tranche de niveaux (même découpage que les textes du jeu)
LEVEL_TIERS = [(1, 14, (0, 190, 255)),      # bleu : phrases simples
               (15, 19, (170, 110, 255)),   # violet : chiffres
               (20, 25, (255, 200, 60))]    # or : majuscules et symboles
TIER_TEXT = {1: "phrases simples", 15: "chiffres", 20: "majuscules et symboles"}
CARD_W, CARD_H, CARD_GAP = 170, 84, 16
GRID_X = (1200 - (5 * CARD_W + 4 * CARD_GAP)) // 2
GRID_Y = 130


def tier_color(level):
    for lo, hi, color in LEVEL_TIERS:
        if lo <= level <= hi:
            return color
    return WHITE


def tier_text(level):
    return TIER_TEXT[1] if level < 15 else (TIER_TEXT[15] if level < 20 else TIER_TEXT[20])


def draw_lock(screen, cx, cy, color):
    """Cadenas dessiné (pas de texte) pour les niveaux verrouillés."""
    pygame.draw.arc(screen, color, (cx - 8, cy - 14, 16, 16), 0, math.pi, 3)
    pygame.draw.rect(screen, color, (cx - 10, cy - 4, 20, 16), border_radius=4)


def show_levels_menu(screen, font, data):
    unlocked = data.get("unlocked_level", 1)
    selected_lvl = data.get("level", 1)
    big = pygame.font.SysFont("Arial", 40, bold=True)
    small = pygame.font.SysFont("Arial", 20)
    ghosts = data.get("ghosts", {}) if isinstance(data.get("ghosts"), dict) else {}

    running = True
    while running:
        screen.fill((10, 10, 30))
        mouse_pos = pygame.mouse.get_pos()
        title = font.render("SÉLECTION DU NIVEAU", True, BLUE)
        screen.blit(title, title.get_rect(center=(600, 70)))

        card_rects = {}
        for i in range(25):
            lvl_num = i + 1
            row, col = i // 5, i % 5
            rect = pygame.Rect(GRID_X + col * (CARD_W + CARD_GAP), GRID_Y + row * (CARD_H + CARD_GAP), CARD_W, CARD_H)
            card_rects[lvl_num] = rect
            if rect.collidepoint(mouse_pos) and lvl_num <= unlocked:
                selected_lvl = lvl_num

            is_unlocked = lvl_num <= unlocked
            color = tier_color(lvl_num) if is_unlocked else (70, 70, 85)
            if lvl_num == selected_lvl:
                draw_glow(screen, rect, color)
            pygame.draw.rect(screen, (22, 22, 46), rect, border_radius=12)
            pygame.draw.rect(screen, color, rect, width=2, border_radius=12)

            if is_unlocked:
                num_surf = big.render(str(lvl_num), True, WHITE if lvl_num == selected_lvl else color)
                screen.blit(num_surf, (rect.x + 14, rect.y + 10))
                stored = ghosts.get(str(lvl_num))
                time_text = f"{stored['time']:.2f} s" if stored else "— "
                time_surf = small.render(time_text, True, GRAY)
                screen.blit(time_surf, time_surf.get_rect(bottomright=(rect.right - 12, rect.bottom - 8)))
            else:
                draw_lock(screen, rect.centerx, rect.centery, color)

        # panneau d'information du niveau sélectionné
        panel = pygame.Rect(GRID_X, 620, 5 * CARD_W + 4 * CARD_GAP, 80)
        pygame.draw.rect(screen, (15, 15, 35), panel, border_radius=12)
        pygame.draw.rect(screen, tier_color(selected_lvl), panel, width=2, border_radius=12)
        slow, _, fast = get_bot_wpms(selected_lvl)
        info = f"Niveau {selected_lvl}  ·  {tier_text(selected_lvl)}  ·  bots : {round(slow)} à {round(fast)} WPM"
        screen.blit(small.render(info, True, WHITE), (panel.x + 18, panel.y + 12))
        stored = ghosts.get(str(selected_lvl))
        best = f"Meilleur temps : {stored['time']:.2f} s" if stored else "Meilleur temps : aucune course enregistrée"
        screen.blit(small.render(best, True, GRAY), (panel.x + 18, panel.y + 44))

        hint = font.render("Clic souris pour choisir  |  ECHAP pour retour", True, GRAY)
        screen.blit(hint, hint.get_rect(center=(600, 745)))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "back"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for lvl_num, rect in card_rects.items():
                    if rect.collidepoint(mouse_pos) and lvl_num <= unlocked:
                        data["level"] = lvl_num
                        return "play_selected"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "back"
                row = (selected_lvl - 1) // 5
                col = (selected_lvl - 1) % 5
                if event.key == pygame.K_UP:
                    row = (row - 1) % 5
                elif event.key == pygame.K_DOWN:
                    row = (row + 1) % 5
                elif event.key == pygame.K_LEFT:
                    col = (col - 1) % 5
                elif event.key == pygame.K_RIGHT:
                    col = (col + 1) % 5
                new_selected = row * 5 + col + 1
                if new_selected <= unlocked:
                    selected_lvl = new_selected
                if event.key == pygame.K_RETURN:
                    data["level"] = selected_lvl
                    return "play_selected"
    return "back"


def run_choice_screen(screen, font, title, items, start_y=260, spacing=70):
    """Écran de choix générique. items = liste de (texte, actif).
    Retourne l'index choisi, None (ECHAP) ou "quit" (fermeture de la fenêtre)."""
    texts = [text for text, _ in items]
    disabled = [i for i, (_, enabled) in enumerate(items) if not enabled]
    selected = next(i for i, (_, enabled) in enumerate(items) if enabled)
    clock = pygame.time.Clock()

    while True:
        clock.tick(60)
        mouse_pos = pygame.mouse.get_pos()

        draw_animated_background(screen)
        title_surf = font.render(title, True, BLUE)
        screen.blit(title_surf, title_surf.get_rect(center=(600, 120)))
        rects = menu_list(screen, font, texts, selected, disabled, 300, start_y, spacing)
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    step = -1 if event.key == pygame.K_UP else 1
                    for _ in range(len(items)):
                        selected = (selected + step) % len(items)
                        if selected not in disabled:
                            break
                elif event.key == pygame.K_RETURN:
                    return selected

            if event.type == pygame.MOUSEMOTION:
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mouse_pos) and i not in disabled:
                        selected = i

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mouse_pos) and i not in disabled:
                        return i


def show_lan_menu(screen, font):
    """Sous-menu LAN. Retourne ("play_network", net_manager), "quit" ou "back"."""
    items = [("Héberger une partie", True), ("Rejoindre une partie", True), ("Retour", True)]
    while True:
        choice = run_choice_screen(screen, font, "MULTIJOUEUR - LAN", items)
        if choice == "quit":
            return "quit"
        if choice is None or choice == 2:
            return "back"
        if choice == 0:
            res, net = show_lobby_host(screen, font)
        else:
            res, net = show_lobby_client(screen, font)
        if res == "play_network":
            return ("play_network", net)
        if res == "quit":
            return "quit"
        # sinon ("menu") : on reste dans le menu LAN


def show_multiplayer_menu(screen, font):
    """Menu Multijoueur. Retourne ("play_network", net_manager), "quit" ou "back"."""
    items = [("LAN", True), ("En ligne (bientôt)", False), ("Retour", True)]
    while True:
        choice = run_choice_screen(screen, font, "MULTIJOUEUR", items)
        if choice == "quit":
            return "quit"
        if choice is None or choice == 2:
            return "back"
        if choice == 0:
            res = show_lan_menu(screen, font)
            if res != "back":
                return res


def show_options(screen, font, data):
    """Réglage du volume des 4 sons du jeu. Sauvegarde à la sortie.
    Retourne "back" ou "quit"."""
    keys = ["menu_music", "race_music", "click", "error", "race_fx", "engine"]
    labels = ["Musique du menu", "Musique de course", "Son de clic", "Son d'erreur", "Effets de course", "Moteur"]

    if not isinstance(data.get("volumes"), dict):
        data["volumes"] = {}
    vols = data["volumes"]
    for k in keys:
        vols[k] = get_volume(data, k)

    # Sons de test (clic / erreur) pour entendre le réglage
    test_sounds = {}
    for k, path in (("click", "assets/click.wav"), ("error", "assets/error.wav"), ("race_fx", "assets/countdown_beep.wav")):
        try:
            test_sounds[k] = pygame.mixer.Sound(resource_path(path))
        except Exception:
            pass

    def set_vol(i, value):
        value = round(min(1.0, max(0.0, value)), 2)
        vols[keys[i]] = value
        if keys[i] == "menu_music":
            pygame.mixer.music.set_volume(value)  # appliqué en direct

    def play_test(i):
        snd = test_sounds.get(keys[i])
        if snd:
            snd.set_volume(vols[keys[i]])
            snd.play()

    bar_x, bar_w = 520, 400
    row_y0, row_gap = 160, 70
    toggle = len(keys)            # ligne « Fantôme » : ON / OFF
    rows_count = len(keys) + 1
    back_rect = pygame.Rect(400, 700, 400, 40)
    selected = 0
    dragging = None
    clock = pygame.time.Clock()

    while True:
        clock.tick(60)
        mouse_pos = pygame.mouse.get_pos()

        if dragging is not None:
            set_vol(dragging, (mouse_pos[0] - bar_x) / bar_w)

        screen.fill((10, 10, 30))
        title = font.render("OPTIONS - VOLUME", True, BLUE)
        screen.blit(title, title.get_rect(center=(600, 100)))

        bar_hitboxes = []
        for i in range(len(keys)):
            y = row_y0 + i * row_gap
            is_sel = (i == selected)
            color = GREEN if is_sel else WHITE
            draw_text(screen, f"> {labels[i]} <" if is_sel else labels[i], font, 100, y, color)

            value = vols[keys[i]]
            filled = int(value * bar_w)
            pygame.draw.rect(screen, (40, 40, 70), (bar_x, y + 12, bar_w, 14), border_radius=7)
            if filled > 0:
                pygame.draw.rect(screen, color if is_sel else GRAY, (bar_x, y + 12, filled, 14),
                                 border_radius=min(7, filled // 2))
            pygame.draw.circle(screen, color, (bar_x + filled, y + 19), 11)
            draw_text(screen, f"{int(round(value * 100))}%", font, bar_x + bar_w + 30, y, color)
            bar_hitboxes.append(pygame.Rect(bar_x - 12, y, bar_w + 24, 40))

        ghost_y = row_y0 + toggle * row_gap
        ghost_on = bool(data.get("ghost", True))
        ghost_color = GREEN if selected == toggle else WHITE
        ghost_text = f"> Fantôme de la meilleure course : {'ON' if ghost_on else 'OFF'} <" if selected == toggle \
            else f"Fantôme de la meilleure course : {'ON' if ghost_on else 'OFF'}"
        draw_text(screen, ghost_text, font, 100, ghost_y, ghost_color)
        toggle_rect = pygame.Rect(90, ghost_y, 1000, 40)

        draw_text(screen, "Haut/Bas : choisir  |  Gauche/Droite : régler", font, 250, 640, GRAY)

        is_hovered = back_rect.collidepoint(mouse_pos)
        txt_back = "[ Cliquer ou ECHAP pour revenir ]" if is_hovered else "Presser ECHAP pour revenir"
        draw_text(screen, txt_back, font, 400, 700, GREEN if is_hovered else GRAY)

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save(data)
                return "quit"

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_rect.collidepoint(mouse_pos):
                    save(data)
                    return "back"
                for i, box in enumerate(bar_hitboxes):
                    if box.collidepoint(mouse_pos):
                        selected = i
                        dragging = i
                        set_vol(i, (mouse_pos[0] - bar_x) / bar_w)
                if toggle_rect.collidepoint(mouse_pos):
                    selected = toggle
                    data["ghost"] = not bool(data.get("ghost", True))

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if dragging is not None:
                    play_test(dragging)
                    dragging = None

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    save(data)
                    return "back"
                elif event.key == pygame.K_UP:
                    selected = (selected - 1) % rows_count
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % rows_count
                elif selected == toggle and event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_RETURN):
                    data["ghost"] = not bool(data.get("ghost", True))
                elif selected != toggle and event.key == pygame.K_LEFT:
                    set_vol(selected, vols[keys[selected]] - 0.05)
                    play_test(selected)
                elif selected != toggle and event.key == pygame.K_RIGHT:
                    set_vol(selected, vols[keys[selected]] + 0.05)
                    play_test(selected)


def menu(screen, font, data):
    # --- CHARGEMENT ET LANCEMENT DE LA MUSIQUE DU MENU ---
    pygame.mixer.init()
    try:
        pygame.mixer.music.load(resource_path("assets/menu_music.mp3"))
        pygame.mixer.music.set_volume(get_volume(data, "menu_music"))
        pygame.mixer.music.play(-1)  # -1 permet de jouer la musique en boucle
    except pygame.error:
        print("Avertissement : Fichier 'menu_music.mp3' introuvable.")

    options = [
        "Nouvelle Partie",
        "Continuer",
        "Multijoueur",
        "Selectionner Niveau",
        "Options",
        "Records",
        "Aide",
        "But du Jeu",
        "Quitter"
    ]
    selected = 0
    clock = pygame.time.Clock()
    fade_end = [0.0]    # fin du fondu depuis le noir au retour dans le menu

    def open_screen(fn, *args):
        """Ouvre un écran avec un fondu vers le noir, puis mémorise le retour au menu."""
        fade_out(screen, clock)
        result = fn(*args)
        fade_end[0] = time.time() + 0.2
        return result

    def activate(index):
        """Exécute l'option choisie.
        Retourne la valeur à renvoyer à main.py, ou None pour rester dans le menu."""
        if index == 0:
            pygame.mixer.music.stop()
            return "new"
        if index == 1:
            pygame.mixer.music.stop()
            return "continue"
        if index == 2:
            res = open_screen(show_multiplayer_menu, screen, font)
            if isinstance(res, tuple):  # ("play_network", net_manager)
                pygame.mixer.music.stop()
                return res
            if res == "quit":
                pygame.mixer.music.stop()
                return "quit"
            return None
        if index == 3:
            res = open_screen(show_levels_menu, screen, font, data)
            if res == "play_selected":
                pygame.mixer.music.stop()
                return "play_selected"
            return None
        if index == 4:
            if open_screen(show_options, screen, font, data) == "quit":
                pygame.mixer.music.stop()
                return "quit"
            return None
        if index == 5:
            open_screen(show_records, screen, font, data)
        elif index == 6:
            open_screen(show_help, screen, font)
        elif index == 7:
            open_screen(show_objective, screen, font)
        elif index == 8:
            pygame.mixer.music.stop()
            return "quit"
        return None

    while True:
        clock.tick(60)
        mouse_pos = pygame.mouse.get_pos()

        draw_animated_background(screen)
        draw_text(screen, "NITROTYPE GALAXY", font, 400, 40, GREEN)

        # Liste des options (ui.py) ; les zones cliquables viennent du même calcul
        option_rects = menu_list(screen, font, options, selected, (), 300, 130, 62)
        draw_fade_in(screen, fade_end[0])

        unlocked = data.get("unlocked_level", 1)
        current_sel = data.get("level", 1)
        pygame.draw.rect(screen, (30, 25, 60), (300, 700, 600, 50), border_radius=10)
        draw_text(screen, f"Niveau actif : Niveau {current_sel}  (Max débloqué: {unlocked})", font, 350, 710, WHITE)

        version_font = pygame.font.SysFont("Arial", 20)
        version_surf = version_font.render(GAME_VERSION_TEXT, True, GRAY)
        screen.blit(version_surf, version_surf.get_rect(bottomright=(1180, 790)))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.mixer.music.stop()
                return "quit"

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % len(options)
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(options)
                elif event.key == pygame.K_RETURN:
                    result = activate(selected)
                    if result is not None:
                        return result

            if event.type == pygame.MOUSEMOTION:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i
                        result = activate(i)
                        if result is not None:
                            return result
                        break

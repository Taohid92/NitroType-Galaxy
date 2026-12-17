import math

import pygame

# --- COULEURS COMPLÈTES POUR LE JEU ---
WHITE = (255, 255, 255)
GREEN = (0, 255, 150)
GRAY = (150, 150, 150)
BLACK = (0, 0, 0)
RED = (255, 70, 70)
BLUE = (0, 190, 255)

AI_COLORS = [
    (255, 165, 0),  
    (155, 89, 182), 
    (241, 196, 15)  
]

def draw_text(screen, text, font, x, y, color=WHITE):
    img = font.render(text, True, color)
    screen.blit(img, (x, y))

def draw_glow(screen, rect, color):
    """Halo lumineux pulsant autour d'une zone (entrée sélectionnée)."""
    pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 1000.0 * 4)   # 0 à 1, environ 0,6 Hz
    glow = pygame.Surface((rect.w + 24, rect.h + 16), pygame.SRCALPHA)
    alpha = int(35 + 55 * pulse)
    pygame.draw.rect(glow, (color[0], color[1], color[2], alpha), glow.get_rect(), border_radius=12)
    screen.blit(glow, (rect.x - 12, rect.y - 8))


def menu_list(screen, font, options, selected, disabled=(), x=300, y=160, spacing=65):
    """Dessine une liste de choix et retourne la zone cliquable (Rect) de chaque entrée.
    disabled : indices des entrées grisées (non sélectionnables)."""
    rects = []
    for i, opt in enumerate(options):
        if i in disabled:
            color = GRAY
            display_text = opt
        elif i == selected:
            color = GREEN
            display_text = f"> {opt} <"
        else:
            color = WHITE
            display_text = opt

        line_y = y + i * spacing
        text_w, text_h = font.size(opt)
        rect = pygame.Rect(x, line_y, text_w + 40, text_h)
        if i == selected and i not in disabled:
            draw_glow(screen, rect, GREEN)
        draw_text(screen, display_text, font, x, line_y, color)
        rects.append(rect)
    return rects

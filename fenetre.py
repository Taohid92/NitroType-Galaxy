import pygame

# Résolution logique du jeu : tout le code (menu, course...) dessine en 1200x800.
LOGICAL_W, LOGICAL_H = 1200, 800

# True  : le rendu remplit TOUTE la fenêtre (aucune bande noire).
#         Si le ratio de la fenêtre diffère de 3:2, l'image est légèrement étirée.
# False : les proportions sont conservées, avec des bandes noires.
STRETCH_TO_FILL = True

# Fonctions d'origine de pygame (sauvegardées avant remplacement)
_real_flip = pygame.display.flip
_real_get_pos = pygame.mouse.get_pos
_real_event_get = pygame.event.get

_virtual = None  # surface 1200x800 sur laquelle le jeu dessine


def _layout():
    """Retourne (fenêtre, décalage, échelle (sx, sy), taille d'affichage)."""
    win = pygame.display.get_surface()
    ww, wh = win.get_size()
    ww, wh = max(1, ww), max(1, wh)
    if STRETCH_TO_FILL:
        return win, (0, 0), (ww / LOGICAL_W, wh / LOGICAL_H), (ww, wh)
    s = min(ww / LOGICAL_W, wh / LOGICAL_H)
    size = (max(1, int(LOGICAL_W * s)), max(1, int(LOGICAL_H * s)))
    off = ((ww - size[0]) // 2, (wh - size[1]) // 2)
    return win, off, (s, s), size


def _to_logical(pos):
    """Convertit une position fenêtre -> position dans le repère 1200x800."""
    _, off, (sx, sy), _ = _layout()
    x = int((pos[0] - off[0]) / sx)
    y = int((pos[1] - off[1]) / sy)
    return (min(max(x, 0), LOGICAL_W - 1), min(max(y, 0), LOGICAL_H - 1))


def _flip():
    win, off, _, size = _layout()
    if size == (LOGICAL_W, LOGICAL_H) and off == (0, 0):
        win.blit(_virtual, (0, 0))
    else:
        if not STRETCH_TO_FILL:
            win.fill((0, 0, 0))
        win.blit(pygame.transform.smoothscale(_virtual, size), off)
    _real_flip()


def _mouse_get_pos():
    return _to_logical(_real_get_pos())


def _event_get(*args, **kwargs):
    events = _real_event_get(*args, **kwargs)
    for e in events:
        if e.type == pygame.VIDEORESIZE and pygame.version.vernum[0] < 2:
            # pygame 1.9 : il faut recréer la fenêtre à la nouvelle taille
            pygame.display.set_mode((e.w, e.h), pygame.RESIZABLE)
        elif e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            e.pos = _to_logical(e.pos)
    return events


def init_display():
    """Crée la fenêtre redimensionnable et retourne la surface logique 1200x800
    à utiliser comme 'screen' partout dans le jeu."""
    global _virtual
    pygame.display.set_mode((LOGICAL_W, LOGICAL_H), pygame.RESIZABLE)
    _virtual = pygame.Surface((LOGICAL_W, LOGICAL_H))
    pygame.display.flip = _flip
    pygame.mouse.get_pos = _mouse_get_pos
    pygame.event.get = _event_get
    return _virtual

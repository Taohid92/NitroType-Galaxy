import random

# Niveaux 1 à 14 : Phrases classiques (uniquement des lettres minuscules)
LEVELS_1_14 = [
    "la vitesse de la lumiere est une limite absolue dans notre univers",
    "piloter un bolide virtuel demande une concentration maximale",
    "chaque touche enfoncee te rapproche un peu plus de la victoire",
    "les moteurs hurlent sur la piste noire de cette ville cybernetique",
    "garde le rythme et ne regarde jamais en arriere pendant la course",
    "un bon dactylo tape aussi vite que l eclair sur son clavier mecanique",
    "la piste defile sous les roues de mon prototype ultra rapide",
    "concentration et precision sont les cles pour battre les bots de pointe",
    "la nuit est sombre mais les neons de la cite eclairent notre course",
    "garder les doigts bien positionnes permet de gagner de precieuses secondes",
    "le tableau de bord clignote en bleu pendant que la voiture prend de la vitesse",
    "un virage serre approche alors reste calme et continue de taper sans te tromper",
    "les etoiles filent derriere la vitre et le moteur chante a pleine puissance",
    "chaque erreur te ralentit alors prends ton temps et vise la regularite",
    "le circuit traverse la galaxie et les concurrents ne te laisseront aucun repit",
    "sur la ligne droite le turbo se recharge a chaque mot tape correctement",
    "le public retient son souffle quand les trois bolides arrivent cote a cote",
    "un pilote patient observe le texte puis laisse ses doigts courir sur les touches",
    "la poussiere retombe lentement sur la piste apres le passage du dernier concurrent",
    "avant le depart verifie ton clavier ta posture et ta respiration"
]

# Niveaux 15 à 19 : Introduction intensive des Chiffres
LEVELS_15_19 = [
    "le protocole 97 exige une vitesse de reaction de moins de 2 secondes",
    "en 2026 les simulations de course ont augmente leur puissance de 150 pourcent",
    "la vitesse maximale enregistree par l hypercar est de 440 kmh au tour 3",
    "un bon pilote de l espace tape a plus de 90 mots par minute sur son clavier",
    "les 4 moteurs a plasma s activent simultanement a 100 pour cent de leur capacite",
    "le pilote numero 7 a franchi la ligne avec seulement 0.05 secondes d avance",
    "base spatiale 51 veuillez activer les propulseurs secondaires d ici 30 secondes",
    "le compteur affiche 320 kmh alors que le bot numero 2 tente un depassement",
    "la piste fait 12 kilometres et comporte 8 virages serres dont 3 en epingle",
    "il reste 45 secondes avant la fermeture du portail 9 alors accelere au maximum",
    "le tour 5 sur 10 vient de commencer et le pilote 4 reste en tete avec 2 secondes",
    "pour 250 credits le garage installe un turbo de niveau 3 sur ta voiture",
    "le vaisseau 21 quitte l orbite a 18 heures et atteint la lune apres 6 jours",
    "avec 100 pour cent de batterie la voiture parcourt 600 kilometres sans recharge",
    "la zone 6 du circuit ferme a 22 heures et reouvre demain a 7 heures",
    "les 3 premiers pilotes gagnent 500 points 300 points et 100 points"
]

# Niveaux 20 à 25 : Le mode expert (Chiffres + Caractères Spéciaux + Majuscules)
LEVELS_20_25 = [
    "Alerte_Systeme#404: Route-66 surchargee! Activez le turbo-boost de 99$ maintenant!",
    "Pilote_1, visez les 120 WPM pour detruire le Core-X9 et valider le niveau-25!",
    "Erreur_Systeme: Vitesse_Lumiere enclenchee a 100%... Preparez-vous au saut spatial!!!",
    "Le_Quantum-Violet roule a 88.5 m/s... Pouvez-vous battre le record du Bot#3?",
    "Cyber-Race_v2.0: Entrez le code de securite [VITESSE-99] pour debloquer l ultime Plasma-Eclair!",
    "Attention: Zone-De-Danger#3 s active... Boostez votre dactylo a 100% pour survivre!",
    "Bravo_Pilote! Saisissez le code [PROTO-2026] pour surcharger les 4 reacteurs de la voiture!",
    "Mission_Alpha-7: Atteignez le Point-B12 avant 23:59 sinon le Convoi#5 sera detruit!",
    "Code_Rouge! Entrez [ACCES-4096] puis tapez [GO] pour desactiver le Bouclier-X!",
    "Pilote_9, votre score = 12.500 pts (+15%)... Debloquez le Mode-Turbo_v3 maintenant!",
    "Alerte: Temperature=98.6C, Pression=3.2bar, Vitesse=410km/h -> Freinage_Urgence!",
    "Le_Hangar#8 contient 24 prototypes: Cyber-Eclair, Neo-Plasma et Quantum_Z (v1.5)!",
    "Mot_de_passe: Nitro@2026! Ne le partagez avec personne, meme pas avec le Bot#1.",
    "Course_Finale: 3 tours, 0 erreur, 150 WPM minimum... Etes-vous pret(e) a gagner?"
]

def generate_text(level):
    if level < 15:
        selected_pool = LEVELS_1_14
    elif 15 <= level <= 19:
        selected_pool = LEVELS_15_19
    else:
        selected_pool = LEVELS_20_25
        
    if level < 5:
        num_sentences = 1
    elif 5 <= level < 10:
        num_sentences = random.randint(2, 3)
    elif 10 <= level < 15:
        num_sentences = random.randint(3, 4)
    elif 15 <= level < 20:
        num_sentences = random.randint(4, 5)
    else:
        num_sentences = random.randint(5, 6)

    # random.sample : chaque phrase n'apparaît qu'une seule fois dans un même texte
    combined_phrases = random.sample(selected_pool, min(num_sentences, len(selected_pool)))

    return " ".join(combined_phrases)

# ==========================================================
# DIFFICULTÉ DES BOTS (réglable ici)
# ==========================================================
# WPM = mots par minute, comme affiché dans le jeu (mots séparés par des espaces).
BOT_WPM_LEVEL_1 = 18     # vitesse de référence au niveau 1
BOT_WPM_LEVEL_25 = 52    # vitesse de référence au niveau 25 (un bon dactylo : ~60 WPM)
BOT_FACTORS = [0.85, 1.0, 1.15]    # Bot 1 (Orange), Bot 2 (Violet), Bot 3 (Jaune)


def get_bot_wpms(level):
    """WPM visé par chacun des 3 bots au niveau donné (progression linéaire)."""
    level = min(25, max(1, level))
    base = BOT_WPM_LEVEL_1 + (level - 1) * (BOT_WPM_LEVEL_25 - BOT_WPM_LEVEL_1) / 24
    return [base * f for f in BOT_FACTORS]


def get_ai_speeds(level, text=None):
    """Vitesse des bots en pixels par image (60 images/s), calibrée sur leur WPM cible.
    Une voiture parcourt 120 px par caractère : vitesse = WPM x (caractères par mot) / 30."""
    chars_per_word = 6.0
    if text and text.split():
        chars_per_word = len(text) / len(text.split())
    return [wpm * chars_per_word / 30.0 for wpm in get_bot_wpms(level)]


# ==========================================================
# MODE LAN : difficulté choisie par l'hôte (texte de la course)
# ==========================================================
LAN_DIFFICULTIES = ("facile", "normal", "difficile", "expert")
LAN_DIFFICULTY_LABELS = {"facile": "Facile", "normal": "Normal", "difficile": "Difficile", "expert": "Expert"}

# Nombre de phrases par difficulté.
# "normal" utilise les phrases du mode LAN d'origine (race.py) ; les autres piochent dans les pools solo.
LAN_SENTENCES = {"facile": 2, "normal": 2, "difficile": 3, "expert": 3}
LAN_POOLS = {"facile": LEVELS_1_14, "difficile": LEVELS_15_19, "expert": LEVELS_20_25}


def generate_lan_text(seed, difficulty):
    """Texte LAN pour facile / difficile / expert : phrases tirées sans répétition avec la graine.
    Tous les joueurs ayant la même graine et la même difficulté obtiennent le même texte."""
    rng = random.Random(seed)
    pool = LAN_POOLS[difficulty]
    return " ".join(rng.sample(pool, min(LAN_SENTENCES[difficulty], len(pool))))


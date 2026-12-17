import json
import math
import random
import socket
import threading
import time
import uuid

from levels import LAN_DIFFICULTIES

# ==========================================================
# CONSTANTES RÉSEAU
# ==========================================================
GAME_PORT = 5555          # port de jeu (hôte)
DISCOVERY_PORT = 5556     # port d'annonce des salons (broadcast)
GAME_TAG = "NitroTypeGalaxy"
PROTOCOL_VERSION = 1
MAX_PLAYERS = 4           # 3 pistes adverses + la piste du joueur (voir race.py)
TIMEOUT = 6.0             # secondes sans nouvelle d'un joueur / de l'hôte => considéré perdu
SEND_INTERVAL = 0.05      # 20 envois par seconde
JOIN_RETRY = 0.25         # intervalle entre deux demandes de connexion
JOIN_TIMEOUT = 5.0        # abandon si l'hôte ne répond pas
BEACON_INTERVAL = 1.0     # annonce du salon toutes les secondes
HOST_TTL = 4.0            # un salon non annoncé depuis ce délai disparaît de la liste
MAX_NAME = 14


def get_local_ip():
    """ Récupère automatiquement l'adresse IP locale de la machine sur le réseau LAN """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Aucune connexion réelle n'est établie : on demande juste quelle interface serait utilisée
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        pass
    # Réseau local sans accès Internet (pas de passerelle) : repli sur le nom de la machine
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip:
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def get_local_ips():
    """Toutes les adresses IPv4 locales (hors boucle locale), l'adresse principale en premier."""
    ips = []
    main_ip = get_local_ip()
    if main_ip and not main_ip.startswith("127."):
        ips.append(main_ip)
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


def clean_name(value, default="Joueur"):
    """Nettoie un nom (caractères imprimables, longueur limitée)."""
    text = "".join(c for c in str(value) if c.isprintable()).strip()
    return text[:MAX_NAME] or default


def _udp_socket():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Windows : évite les ConnectionResetError quand un correspondant a fermé son socket
    if hasattr(socket, "SIO_UDP_CONNRESET"):
        try:
            s.ioctl(socket.SIO_UDP_CONNRESET, False)
        except (OSError, ValueError):
            pass
    return s


MAX_CAR_INDEX = 9          # index de voiture accepté (le garage en compte 6)


def _car_value(value):
    """Index de voiture reçu sur le réseau, ramené dans une plage valide."""
    try:
        idx = int(value)
    except (TypeError, ValueError):
        return 0
    return min(MAX_CAR_INDEX, max(0, idx))


def _clamp01(value):
    value = float(value)
    return min(1.0, max(0.0, value))


MAX_RACE_TIME = 3600.0      # une course ne dépasse pas 1 h : au-delà, le temps est rejeté


def _parse_finish_time(value):
    """Temps d'arrivée reçu : None si absent ou aberrant (négatif, NaN, plus d'une heure)."""
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and 0 <= value <= MAX_RACE_TIME else None


# ==========================================================
# DÉCOUVERTE DES SALONS (côté joueur qui rejoint)
# ==========================================================
class LanScanner:
    """Écoute les annonces des salons LAN. Aucune adresse IP à saisir."""

    def __init__(self, port=DISCOVERY_PORT):
        self.error = None
        self.running = True
        self._hosts = {}
        self._lock = threading.Lock()

        self.socket = _udp_socket()
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        try:
            self.socket.bind(("", port))
        except OSError as e:
            self.error = str(e)
            self.running = False
            self.socket.close()
            return
        self.socket.settimeout(0.2)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.running:
            try:
                data, addr = self.socket.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                if not self.running:
                    break
                time.sleep(0.05)
                continue
            try:
                msg = json.loads(data.decode("utf-8"))
                if (not isinstance(msg, dict) or msg.get("g") != GAME_TAG
                        or msg.get("v") != PROTOCOL_VERSION):
                    continue
                port = int(msg.get("port", GAME_PORT))
                if not 1 <= port <= 65535:
                    continue
                entry = {
                    "ip": addr[0],
                    "name": clean_name(msg.get("name"), "Salon"),
                    "port": port,
                    "players": int(msg.get("n", 1)),
                    "max": int(msg.get("max", MAX_PLAYERS)),
                    "last_seen": time.time(),
                }
            except (ValueError, TypeError):
                continue
            with self._lock:
                self._hosts[(entry["ip"], entry["port"])] = entry

    def get_hosts(self):
        """Salons actuellement visibles : liste de dicts (ip, name, port, players, max)."""
        now = time.time()
        with self._lock:
            for key in [k for k, h in self._hosts.items() if now - h["last_seen"] > HOST_TTL]:
                del self._hosts[key]
            hosts = [dict(h) for h in self._hosts.values()]
        hosts.sort(key=lambda h: (h["name"], h["ip"]))
        return hosts

    def stop(self):
        self.running = False
        try:
            self.socket.close()
        except OSError:
            pass


# ==========================================================
# GESTIONNAIRE RÉSEAU (hôte ou client)
# ==========================================================
class NetworkManager:
    """
    Topologie en étoile : les clients parlent à l'hôte, l'hôte redistribue l'état à tous.
    Messages JSON (UDP) :
      client -> hôte : {"t":"join","id","name"}   demande de connexion (répétée jusqu'à réponse)
                       {"t":"st","id","progress","typed","ready","ft"}   état du joueur (20 fois/s)
                       {"t":"leave","id"}
      hôte -> clients: {"t":"state","state","seed","go","players":[...]}   (20 fois/s)
                       {"t":"full"} / {"t":"busy"} / {"t":"closed"}
    États de la partie : "lobby" -> "starting" (choix des voitures) -> "racing" (départ donné).
    """

    def __init__(self, is_host, host_ip=None, port=GAME_PORT,
                 discovery_port=DISCOVERY_PORT, beacon_targets=None):
        self.is_host = is_host
        self.port = port
        self.discovery_port = discovery_port
        self.host_ip = host_ip if host_ip else get_local_ip()
        self.my_id = uuid.uuid4().hex[:8]
        self.my_name = clean_name(socket.gethostname())

        self.running = True
        self.error = None            # "bind" | "full" | "busy" | "timeout"
        self._stopped = False
        self._lock = threading.RLock()
        self._stop_event = threading.Event()

        # --- état partagé (toujours accédé avec le verrou) ---
        # progress = position de la voiture ; typed = vraie progression de frappe (sert au classement)
        self.players = {}            # id -> {name, progress, typed, finish_time, ready, is_host} (ordre d'arrivée)
        self.state = "lobby"
        self.seed = None
        self.go = False
        self.difficulty = "normal"   # difficulté de la course LAN, réglée par l'hôte
        self.round = 0               # numéro de la manche : augmente à chaque revanche
        self._me = {"progress": 0.0, "typed": 0.0, "car": 0, "finish_time": None, "ready": False}
        self._clients = {}           # (hôte) id -> {"addr", "last_seen"}

        # --- côté client ---
        self.joined = False
        self.kicked = False
        self.host_lost = False
        self._last_host_msg = time.time()
        self._join_started = time.time()
        self._last_join = 0.0

        self.socket = _udp_socket()
        self.socket.settimeout(0.1)   # empêche le thread de réception de bloquer

        try:
            self.socket.bind(("", self.port if is_host else 0))
        except OSError as e:
            print(f"[RÉSEAU] Erreur de bind: {e}")
            self.error = "bind"
            self.running = False
            return

        if is_host:
            self.players[self.my_id] = {"name": self.my_name, "progress": 0.0, "typed": 0.0, "car": 0,
                                        "finish_time": None, "ready": False, "is_host": True}
            self.joined = True
            print(f"[SERVEUR] Salon ouvert sur {self.host_ip}:{self.port}")
        else:
            print(f"[CLIENT] Connexion à {self.host_ip}:{self.port}")

        threading.Thread(target=self._recv_loop, daemon=True).start()
        threading.Thread(target=self._send_loop, daemon=True).start()
        if is_host:
            self._beacon_targets = beacon_targets
            threading.Thread(target=self._beacon_loop, daemon=True).start()

    # ------------------------------------------------------
    # API utilisée par les écrans et par race.py
    # ------------------------------------------------------
    @property
    def race_started(self):
        with self._lock:
            return self.state in ("starting", "racing")

    def get_players(self):
        """Tous les joueurs (hôte en premier) : liste de (id, infos)."""
        with self._lock:
            return [(pid, dict(info)) for pid, info in self.players.items()]

    def get_opponents(self):
        """Les autres joueurs : liste de (id, infos)."""
        with self._lock:
            return [(pid, dict(info)) for pid, info in self.players.items() if pid != self.my_id]

    def send_update(self, progress, finish_time=None, typed=None):
        """Enregistre notre progression (0.0 à 1.0) ; elle est envoyée automatiquement 20 fois/s.
        progress : position de la voiture ; typed : vraie progression de frappe (par défaut = progress) ;
        finish_time : temps (s) mis pour finir la frappe ; None = inchangé."""
        with self._lock:
            self._me["progress"] = _clamp01(progress)
            self._me["typed"] = _clamp01(progress if typed is None else typed)
            if finish_time is not None:
                self._me["finish_time"] = float(finish_time)
            self._sync_me_locked()

    def set_ready(self):
        """Annonce que notre voiture est choisie."""
        with self._lock:
            self._me["ready"] = True
            self._sync_me_locked()

    def set_car(self, car_index):
        """Notre voiture choisie (index dans le garage), partagée avec les autres joueurs."""
        with self._lock:
            self._me["car"] = _car_value(car_index)
            self._sync_me_locked()

    def set_difficulty(self, value):
        """(Hôte) Règle la difficulté de la prochaine course. Sans effet pour un client."""
        with self._lock:
            if self.is_host and value in LAN_DIFFICULTIES:
                self.difficulty = value

    def start_rematch(self):
        """(Hôte) Nouvelle manche avec les joueurs encore connectés : nouvelle graine, voiture et
        difficulté à rechoisir. Les joueurs partis sont retirés. Les clients suivent via le numéro de manche."""
        with self._lock:
            if not self.is_host or self.state not in ("racing", "finished"):
                return False
            for pid in [pid for pid, p in self.players.items() if p.get("gone")]:
                del self.players[pid]
            if self._active_count_locked() < 2:
                return False
            self.round += 1
            self.seed = random.randint(1, 2 ** 31 - 1)
            self.state = "starting"
            self.go = False
            self._me.update({"progress": 0.0, "typed": 0.0, "finish_time": None, "ready": False})
            for p in self.players.values():
                p.update({"progress": 0.0, "typed": 0.0, "finish_time": None, "ready": False})
            return True

    def _active_count_locked(self):
        """Nombre de joueurs encore présents (hors joueurs partis en cours de course)."""
        return sum(1 for p in self.players.values() if not p.get("gone"))

    def all_ready(self):
        with self._lock:
            return bool(self.players) and all(p["ready"] for p in self.players.values())

    def start_race(self):
        """(Hôte) Ferme le salon et lance la partie. Retourne False s'il y a moins de 2 joueurs."""
        with self._lock:
            if not self.is_host or self.state != "lobby" or len(self.players) < 2:
                return False
            self.seed = random.randint(1, 2 ** 31 - 1)   # même texte pour tous
            self.state = "starting"
            self.go = False
            self._me.update({"progress": 0.0, "typed": 0.0, "finish_time": None, "ready": False})
            for p in self.players.values():
                p.update({"progress": 0.0, "typed": 0.0, "finish_time": None, "ready": False})
            return True

    def send_go(self):
        """(Hôte) Donne le signal de départ ; il est répété dans chaque message d'état."""
        with self._lock:
            if self.is_host:
                self.state = "racing"
                self.go = True

    def stop(self):
        if self._stopped:
            return
        self._stopped = True
        was_running = self.running
        self.running = False
        self._stop_event.set()
        if was_running:
            try:
                if self.is_host:
                    with self._lock:
                        addrs = [c["addr"] for c in self._clients.values()]
                    for addr in addrs:
                        self._send({"t": "closed"}, addr)
                else:
                    self._send({"t": "leave", "id": self.my_id}, (self.host_ip, self.port))
            except Exception:
                pass
        try:
            self.socket.close()
        except OSError:
            pass

    # ------------------------------------------------------
    # Interne
    # ------------------------------------------------------
    def _sync_me_locked(self):
        if self.is_host and self.my_id in self.players:
            self.players[self.my_id].update(self._me)

    def _send(self, msg, addr):
        try:
            self.socket.sendto(json.dumps(msg).encode("utf-8"), addr)
        except OSError:
            pass

    def _recv_loop(self):
        while self.running:
            try:
                data, addr = self.socket.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                if not self.running:
                    break
                time.sleep(0.05)   # ex. ConnectionResetError sous Windows : on continue d'écouter
                continue
            try:
                msg = json.loads(data.decode("utf-8"))
                if not isinstance(msg, dict):
                    continue
                if self.is_host:
                    self._handle_host(msg, addr)
                else:
                    self._handle_client(msg, addr)
            except Exception as e:   # un paquet invalide ne doit jamais arrêter l'écoute
                print(f"[RÉSEAU] Paquet ignoré: {e}")

    # ---------- hôte ----------
    def _handle_host(self, msg, addr):
        kind = msg.get("t")
        pid = str(msg.get("id", ""))[:16]
        if not pid:
            return
        now = time.time()

        if kind == "join":
            with self._lock:
                client = self._clients.get(pid)
                if client:                       # demande répétée : on rafraîchit seulement
                    client["addr"] = addr
                    client["last_seen"] = now
                    return
                if self.state != "lobby":
                    reply = {"t": "busy"}
                elif len(self.players) >= MAX_PLAYERS:
                    reply = {"t": "full"}
                else:
                    reply = None
                    base = clean_name(msg.get("name"))
                    taken = {p["name"] for p in self.players.values()}
                    name, n = base, 2
                    while name in taken:         # deux machines au même nom : on les distingue
                        name = f"{base} ({n})"
                        n += 1
                    self._clients[pid] = {"addr": addr, "last_seen": now}
                    self.players[pid] = {"name": name, "progress": 0.0, "typed": 0.0, "car": 0, "finish_time": None,
                                         "ready": False, "gone": False, "is_host": False}
            if reply:
                self._send(reply, addr)

        elif kind == "st":
            with self._lock:
                client = self._clients.get(pid)
                if not client or client["addr"] != addr:
                    return
                client["last_seen"] = now
                info = self.players.get(pid)
                try:
                    msg_round = int(msg.get("rd", -1))
                except (TypeError, ValueError):
                    msg_round = -1
                # un message d'une manche précédente (envoyé avant la revanche) est ignoré
                if info is not None and msg_round == self.round:
                    info["progress"] = _clamp01(msg.get("progress", 0.0))
                    info["typed"] = _clamp01(msg.get("typed", msg.get("progress", 0.0)))
                    info["ready"] = bool(msg.get("ready"))
                    info["car"] = _car_value(msg.get("car", 0))
                    info["finish_time"] = _parse_finish_time(msg.get("ft"))

        elif kind == "leave":
            with self._lock:
                client = self._clients.get(pid)
                if client and client["addr"] == addr:
                    del self._clients[pid]
                    self._drop_player_locked(pid)

    def _drop_player_locked(self, pid):
        """Retire un joueur, ou le marque « parti » s'il quitte pendant la course (il apparaît alors en abandon)."""
        info = self.players.get(pid)
        if info is None:
            return
        if self.state in ("racing", "finished") and info.get("finish_time") is None:
            info["gone"] = True
        else:
            del self.players[pid]

    def _build_state_locked(self):
        return {
            "t": "state", "state": self.state, "seed": self.seed, "go": self.go, "difficulty": self.difficulty, "round": self.round,
            "players": [
                {"id": pid, "name": p["name"], "host": p["is_host"], "car": p.get("car", 0), "gone": p.get("gone", False),
                 "progress": round(p["progress"], 4), "typed": round(p["typed"], 4), "ready": p["ready"],
                 "ft": None if p["finish_time"] is None else round(p["finish_time"], 3)}
                for pid, p in self.players.items()
            ],
        }

    def _host_tick(self):
        now = time.time()
        with self._lock:
            for pid, client in list(self._clients.items()):
                if now - client["last_seen"] > TIMEOUT:      # joueur disparu
                    del self._clients[pid]
                    self._drop_player_locked(pid)
            # fin de course : tous les joueurs présents ont franchi la ligne (les joueurs partis ne comptent plus)
            if self.state == "racing":
                active = [p for p in self.players.values() if not p.get("gone")]
                if active and all(p["finish_time"] is not None for p in active):
                    self.state = "finished"
            msg = self._build_state_locked()
            addrs = [c["addr"] for c in self._clients.values()]
        for addr in addrs:
            self._send(msg, addr)

    # ---------- client ----------
    def _handle_client(self, msg, addr):
        kind = msg.get("t")
        now = time.time()

        if kind == "state":
            state = msg.get("state")
            if state not in ("lobby", "starting", "racing", "finished"):
                return
            seed = msg.get("seed")
            seed = int(seed) if seed is not None else None
            players = {}
            for item in msg.get("players", [])[:MAX_PLAYERS]:
                pid = str(item.get("id", ""))[:16]
                if not pid:
                    continue
                players[pid] = {
                    "name": clean_name(item.get("name")),
                    "progress": _clamp01(item.get("progress", 0.0)),
                    "typed": _clamp01(item.get("typed", item.get("progress", 0.0))),
                    "finish_time": _parse_finish_time(item.get("ft")),
                    "ready": bool(item.get("ready")),
                    "is_host": bool(item.get("host")),
                    "car": _car_value(item.get("car", 0)),
                    "gone": bool(item.get("gone")),
                }
            with self._lock:
                self._last_host_msg = now
                self.host_lost = False
                self.state = state
                self.seed = seed
                self.go = bool(msg.get("go"))
                if msg.get("difficulty") in LAN_DIFFICULTIES:
                    self.difficulty = msg.get("difficulty")
                try:
                    new_round = int(msg.get("round", self.round))
                except (TypeError, ValueError):
                    new_round = self.round
                if new_round != self.round:
                    # nouvelle manche (revanche) : on repart de zéro, sans vote ni temps de la manche précédente
                    self.round = new_round
                    self._me.update({"progress": 0.0, "typed": 0.0, "finish_time": None, "ready": False})
                if self.my_id in players:
                    self.joined = True
                elif self.joined:
                    self.kicked = True     # l'hôte nous a retirés (inactivité)
                self.players = players

        elif kind in ("full", "busy"):
            with self._lock:
                if not self.joined:
                    self.error = kind

        elif kind == "closed":
            with self._lock:
                self.host_lost = True

    def _client_tick(self):
        now = time.time()
        msg = None
        with self._lock:
            if self.joined:
                if now - self._last_host_msg > TIMEOUT:
                    self.host_lost = True
                msg = {"t": "st", "id": self.my_id, "rd": self.round, "progress": round(self._me["progress"], 4),
                       "typed": round(self._me["typed"], 4), "car": self._me["car"],
                       "ready": self._me["ready"], "ft": self._me["finish_time"]}
            elif self.error is None:
                if now - self._join_started > JOIN_TIMEOUT:
                    self.error = "timeout"
                elif now - self._last_join >= JOIN_RETRY:
                    self._last_join = now
                    msg = {"t": "join", "id": self.my_id, "name": self.my_name}
        if msg:
            self._send(msg, (self.host_ip, self.port))

    def _send_loop(self):
        while not self._stop_event.wait(SEND_INTERVAL):
            try:
                if self.is_host:
                    self._host_tick()
                else:
                    self._client_tick()
            except Exception as e:
                print(f"[RÉSEAU] Erreur d'envoi: {e}")

    # ---------- annonce du salon (hôte) ----------
    def _beacon_senders(self):
        """Liste de (socket, cibles). Par défaut : un socket par interface locale (lié à son IP),
        pour que l'annonce parte bien sur le bon réseau. beacon_targets imposé = un seul socket (tests)."""
        port = self.discovery_port
        if self._beacon_targets is not None:
            s = _udp_socket()
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            return [(s, list(self._beacon_targets))]
        senders = []
        for ip in get_local_ips():
            s = _udp_socket()
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            try:
                s.bind((ip, 0))
            except OSError:
                s.close()
                continue
            parts = ip.split(".")
            senders.append((s, [("255.255.255.255", port), (".".join(parts[:3] + ["255"]), port)]))
        if not senders:   # aucune interface détectée : on tente quand même un envoi simple
            s = _udp_socket()
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            senders.append((s, [("255.255.255.255", port)]))
        return senders

    def _beacon_loop(self):
        senders = self._beacon_senders()
        try:
            while True:
                with self._lock:
                    is_open = self.state == "lobby"
                    count = len(self.players)
                if is_open:
                    payload = json.dumps({"g": GAME_TAG, "v": PROTOCOL_VERSION, "name": self.my_name,
                                          "port": self.port, "n": count, "max": MAX_PLAYERS}).encode("utf-8")
                    for sock, targets in senders:
                        for target in targets:
                            try:
                                sock.sendto(payload, target)
                            except OSError:
                                pass
                if self._stop_event.wait(BEACON_INTERVAL):
                    break
        finally:
            for sock, _ in senders:
                sock.close()

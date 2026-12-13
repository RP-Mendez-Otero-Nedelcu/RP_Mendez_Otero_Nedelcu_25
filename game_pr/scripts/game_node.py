#!/usr/bin/env python3
"""game_node: Food Court - Manolo's Big Bite, played through ROS1 topics.

Subscribes to /user_information (game_msgs/GameUserMsg) and /keyboard_control
(std_msgs/String) and publishes the final score on /result_information
(std_msgs/Int64). The game runs in three phases: welcome, game and final.

The score is the peak weight reached by Manolo, in grams.
Compatible with Python 3.8 (ROS Noetic) and Pygame 2.x.
"""

import math
import os
import random
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame
import rospy
from game_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import (
    GetUserScore,
    GetUserScoreResponse,
    SetGameDifficulty,
    SetGameDifficultyResponse,
)
from std_msgs.msg import Int64, String

# ---------------------------------------------------------------------------
# Constants (read-only). All mutable state lives inside the classes below.
# ---------------------------------------------------------------------------
WIDTH, HEIGHT, FPS = 1280, 720, 60
CAPTION = "FOOD COURT | Manolo's Big Bite"
AREA = pygame.Rect(430, 150, 420, 420)
LANE = AREA.width / 6
INK = (18, 17, 34)
PAPER = (255, 235, 205)
PURPLE = (178, 97, 247)
PLAYER_SHIRTS = MappingProxyType({
    1: ((231, 66, 75), (255, 155, 159)),
    2: (PURPLE, (217, 157, 255)),
    3: ((60, 142, 245), (145, 197, 255)),
})
PINK = (255, 114, 186)
MINT = (126, 247, 197)
RED = (255, 112, 124)
GOLD = (255, 217, 103)
CYAN = (103, 221, 243)
MUTED = (176, 159, 200)


@dataclass(frozen=True)
class Level:
    start: int
    target: int
    seconds: float
    junk: int
    healthy: int
    golden: int
    size: float
    player_speed: float
    food_speed: float
    spawn_seconds: float
    healthy_chance: float

    @property
    def floor(self):
        return self.start - 20000


# Weight is stored as integer grams: rewards never accumulate rounding errors.
# Each level is a checkpoint with its own timer, target and food values.
LEVELS = (
    Level(70000, 95000, 55, 1200, 2000, 4800, .6, 260, 165, 1.00, .52),
    Level(95000, 125000, 58, 1600, 2600, 6400, .9, 240, 195, .78, .62),
    Level(125000, 160000, 60, 2000, 3200, 8000, 1.3, 215, 230, .56, .69),
    Level(160000, 200000, 64, 2400, 3800, 9600, 1.8, 175, 270, .40, .75),
)
DIFFICULTY_TIME_SCALE = MappingProxyType({"easy": 1.2, "medium": 1.0, "hard": 0.8})
INTRO_SECONDS = 2.6
EXPLOSION_SECONDS = 2.8
# First unlocked level for each power-up (level indices start at zero).
MAGNET_LEVEL = 2
MAGNET_SECONDS = 8.0
MAGNET_RADIUS = 300
MAGNET_FOODS = ("burger", "pizza", "golden_burger")
PARTY_LEVEL = 2
PARTY_SECONDS = 8.0
FOOD_KINDS = ("burger", "pizza", "golden_burger", "tomato", "lettuce",
              "shield", "magnet_burger", "party_pizza")

# Movement commands (same strings as control_node) and their unit vectors.
DIRECTIONS = MappingProxyType({"UP": (0, -1), "DOWN": (0, 1),
                               "LEFT": (-1, 0), "RIGHT": (1, 0)})
# Keys pressed directly in the Pygame window are translated to the same commands.
PYGAME_COMMANDS = MappingProxyType({
    pygame.K_UP: "UP", pygame.K_DOWN: "DOWN", pygame.K_LEFT: "LEFT",
    pygame.K_RIGHT: "RIGHT", pygame.K_SPACE: "SPACE", pygame.K_p: "PAUSE",
    pygame.K_r: "RESTART", pygame.K_RETURN: "ENTER", pygame.K_KP_ENTER: "ENTER",
    pygame.K_q: "QUIT", pygame.K_ESCAPE: "QUIT"})


def kg(grams):
    """Display integer grams as readable kilograms."""
    return "%.1f" % (grams / 1000)


def find_assets_dir(override=""):
    """Locate the optional assets/ folder independently of the shell's cwd.

    Order: ~assets_dir parameter, <game_pr>/assets, <repo root>/assets
    (next to game_pr and game_msgs), then folders relative to this script.
    Returns None when no folder exists: the game then uses procedural art.
    """
    candidates = []
    if override:
        candidates.append(Path(override).expanduser())
    try:
        import rospkg
        package = Path(rospkg.RosPack().get_path("game_pr"))
        candidates += [package / "assets", package.parent / "assets"]
    except Exception:  # rospkg missing or package not indexed: use file paths.
        pass
    script_dir = Path(__file__).resolve().parent
    candidates += [script_dir.parent / "assets", script_dir.parent.parent / "assets",
                   script_dir / "assets"]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    return None


def load_image(assets_dir, filename, size):
    """Missing or damaged optional artwork must never prevent gameplay."""
    if assets_dir is None:
        return None
    try:
        image = pygame.image.load(str(assets_dir / filename)).convert_alpha()
        return pygame.transform.scale(image, size)
    except (pygame.error, OSError, ValueError):
        return None


def pixel_sprite(kind, level=0, player_color=2):
    """Draw original pixel artwork on a small canvas, then scale at runtime."""
    s = pygame.Surface((32, 32), pygame.SRCALPHA)

    def box(color, rect):
        pygame.draw.rect(s, color, rect)

    if kind == "manolo":
        shirt, highlight = PLAYER_SHIRTS[player_color]
        box(INK, (5, 5, 22, 25))
        box((72, 61, 84), (10, 1, 12, 5))
        box((246, 184, 137), (9, 5, 14, 10))
        box(INK, (12, 8, 2, 2))
        box(INK, (20, 8, 2, 2))
        box((149, 79, 83), (15, 12, 5, 1))
        box(shirt, (5, 15, 22, 10 - level))
        box(highlight, (7, 16, 4, 5))
        box((241, 171, 124), (7, 25 - level, 18, level + 1))
        box((244, 184, 137), (2, 17, 4, 8))
        box((244, 184, 137), (26, 17, 4, 8))
        box((67, 103, 188), (7, 26, 8, 4))
        box((67, 103, 188), (18, 26, 7, 4))
        box(PAPER, (5, 30, 10, 2))
        box(PAPER, (18, 30, 10, 2))
    elif kind in ("burger", "golden_burger", "magnet_burger"):
        bun = GOLD if kind == "golden_burger" else (234, 157, 77)
        box(INK, (3, 9, 26, 19))
        box(bun, (5, 8, 22, 7))
        box(bun, (8, 5, 16, 4))
        for x in (10, 16, 22):
            box(PAPER, (x, 9, 2, 1))
        box((98, 199, 114), (4, 15, 24, 3))
        box((231, 88, 92), (5, 18, 22, 2))
        box((99, 51, 49), (5, 20, 22, 4))
        box(bun, (5, 24, 22, 4))
        if kind == "golden_burger":
            box(PAPER, (1, 2, 5, 2))
            box(PAPER, (3, 0, 1, 6))
        elif kind == "magnet_burger":
            box(INK, (7, 0, 19, 13))
            box(CYAN, (9, 1, 5, 8))
            box(PINK, (19, 1, 5, 8))
            box(CYAN, (12, 7, 10, 4))
            box(PAPER, (9, 0, 5, 3))
            box(PAPER, (19, 0, 5, 3))
    elif kind == "shield":
        pygame.draw.polygon(s, INK, [(3, 4), (29, 4), (27, 22), (16, 31), (5, 22)])
        pygame.draw.polygon(s, CYAN, [(6, 7), (26, 7), (24, 20), (16, 27), (8, 20)])
        pygame.draw.lines(s, PAPER, False, [(11, 15), (15, 20), (23, 10)], 3)
    elif kind in ("pizza", "party_pizza"):
        pygame.draw.polygon(s, INK, [(4, 3), (29, 10), (12, 31)])
        pygame.draw.polygon(s, GOLD, [(6, 6), (26, 11), (13, 27)])
        pygame.draw.line(s, (214, 130, 76), (6, 5), (27, 11), 4)
        for pos in ((12, 12), (20, 14), (14, 21)):
            pygame.draw.circle(s, RED, pos, 3)
        if kind == "party_pizza":
            pygame.draw.line(s, PINK, (6, 5), (27, 11), 4)
            pygame.draw.polygon(s, INK, [(24, 0), (27, 4), (31, 5), (27, 8),
                                        (25, 12), (22, 8), (18, 6), (22, 4)])
            pygame.draw.polygon(s, PAPER, [(24, 1), (26, 5), (30, 5), (26, 7),
                                          (25, 10), (23, 7), (20, 6), (23, 5)])
    elif kind == "tomato":
        pygame.draw.circle(s, INK, (16, 18), 13)
        pygame.draw.circle(s, (229, 74, 96), (16, 18), 11)
        box((255, 166, 159), (8, 12, 4, 6))
        pygame.draw.polygon(s, MINT, [(15, 3), (18, 9), (25, 7),
                                    (19, 13), (11, 11), (7, 6), (14, 8)])
    else:
        for x, y in ((10, 14), (20, 13), (12, 22), (22, 22), (16, 8)):
            pygame.draw.circle(s, (45, 107, 81), (x, y), 8)
            pygame.draw.circle(s, (112, 218, 132), (x, y), 6)
        pygame.draw.line(s, PAPER, (16, 29), (16, 10), 2)
        pygame.draw.line(s, PAPER, (16, 21), (23, 16), 2)
    return s


def graduate_sprite():
    """Dress the original pixel-art Manolo in a gown, cap and diploma."""
    s = pygame.Surface((80, 96), pygame.SRCALPHA)
    skin = (246, 184, 137)
    robe = (38, 34, 59)

    def box(color, rect):
        pygame.draw.rect(s, color, rect)

    pygame.draw.ellipse(s, (12, 9, 27, 100), (10, 89, 62, 6))
    box(INK, (22, 86, 15, 8))
    box(INK, (44, 86, 15, 8))
    box((93, 79, 113), (24, 90, 11, 2))
    box((93, 79, 113), (46, 90, 11, 2))
    pygame.draw.polygon(s, INK, [(23, 38), (57, 38), (70, 58), (65, 67),
                                (59, 63), (63, 89), (17, 89), (21, 63),
                                (15, 68), (9, 59)])
    pygame.draw.polygon(s, robe, [(25, 40), (55, 40), (59, 86), (21, 86)])
    box((54, 46, 78), (14, 51, 10, 13))
    box((54, 46, 78), (57, 48, 9, 14))
    box((66, 53, 92), (36, 54, 5, 31))
    pygame.draw.polygon(s, PURPLE, [(25, 39), (40, 50), (55, 39),
                                   (57, 47), (40, 61), (23, 47)])
    pygame.draw.polygon(s, GOLD, [(28, 42), (32, 45), (28, 82), (24, 82)])
    pygame.draw.polygon(s, GOLD, [(48, 45), (52, 42), (56, 82), (52, 82)])
    box(INK, (26, 17, 28, 25))
    box(skin, (29, 20, 22, 19))
    box((72, 61, 84), (29, 18, 22, 5))
    box(INK, (32, 27, 3, 3))
    box(INK, (45, 27, 3, 3))
    box((217, 147, 112), (39, 30, 3, 3))
    box((149, 79, 83), (34, 34, 13, 4))
    box(PAPER, (36, 34, 9, 2))
    box(INK, (27, 14, 26, 8))
    pygame.draw.polygon(s, INK, [(15, 11), (40, 0), (66, 11), (40, 23)])
    pygame.draw.polygon(s, (63, 54, 89), [(21, 10), (40, 3), (59, 10), (40, 18)])
    pygame.draw.lines(s, GOLD, False, [(40, 11), (62, 15), (62, 30)], 2)
    box(GOLD, (39, 10, 3, 3))
    box(GOLD, (60, 29, 5, 7))
    box(skin, (19, 61, 10, 9))
    box(skin, (61, 55, 9, 10))
    box(INK, (28, 56, 44, 20))
    box(PAPER, (30, 58, 40, 16))
    box((224, 191, 139), (29, 57, 4, 18))
    box(GOLD, (68, 57, 4, 18))
    box((147, 108, 78), (36, 61, 24, 1))
    box((147, 108, 78), (36, 64, 17, 1))
    pygame.draw.polygon(s, RED, [(52, 66), (59, 66), (60, 80),
                                (56, 77), (51, 81)])
    box(RED, (53, 58, 5, 14))
    pygame.draw.circle(s, PINK, (55, 67), 5)
    pygame.draw.circle(s, GOLD, (55, 67), 2)
    box(skin, (28, 72, 9, 5))
    box(skin, (63, 72, 8, 5))
    return s


class Jugador:
    """Manolo (the player): continuous movement along exactly one active axis."""

    def __init__(self, assets_dir, color=2):
        self.weight = 70000
        self.maximum = 70000
        self.position = pygame.Vector2(AREA.center)
        self.level = 0
        self.reset_abilities()
        self.rect = pygame.Rect(0, 0, 1, 1)
        self.artwork = []
        for index, config in enumerate(LEVELS):
            side = round(LANE * config.size)
            self.artwork.append(
                load_image(assets_dir, "manolo_level%d.png" % (index + 1), (side, side))
                or load_image(assets_dir, "manolo_phase%d.png" % (index + 1), (side, side)))
        self.set_color(color)
        self.resize()

    def set_color(self, color):
        self.images = []
        for index, artwork in enumerate(self.artwork):
            if artwork is None:
                side = round(LANE * LEVELS[index].size)
                image = pygame.transform.scale(pixel_sprite("manolo", index, color), (side, side))
            elif color == 2:
                image = artwork
            else:
                image = artwork.copy()
                image.fill(PLAYER_SHIRTS[color][1], special_flags=pygame.BLEND_RGB_MULT)
            self.images.append(image)

    def resize(self):
        side = round(LANE * LEVELS[self.level].size)
        self.rect.size = (side, side)
        self.clamp()

    def clamp(self):
        half = self.rect.width / 2
        self.position.x = max(AREA.left + half, min(AREA.right - half, self.position.x))
        self.position.y = max(AREA.top + half, min(AREA.bottom - half, self.position.y))
        self.rect.center = (round(self.position.x), round(self.position.y))
        self.rect.clamp_ip(AREA)

    def reset_abilities(self):
        self.facing = pygame.Vector2(0, 1)
        self.dash_direction = self.facing.copy()
        self.dash_left = 0.0
        self.dash_cooldown = 0.0
        self.shield_left = 0.0
        self.magnet_left = 0.0
        self.party_left = 0.0

    def dash(self, direction):
        """Dash towards the active direction (or the facing one if standing still)."""
        if self.dash_cooldown > 0 or self.dash_left > 0:
            return False
        self.dash_direction = (pygame.Vector2(DIRECTIONS[direction]) if direction
                               else self.facing.copy())
        self.facing = self.dash_direction.copy()
        self.dash_left = .16
        self.dash_cooldown = 4.0
        return True

    def update(self, dt, direction):
        # A dash is swept through normal collision substeps, never a teleport.
        if self.dash_left > 0:
            travel = min(dt, self.dash_left)
            self.position += self.dash_direction * 750 * travel
            self.dash_left = max(0, self.dash_left - dt)
        elif direction:
            self.facing = pygame.Vector2(DIRECTIONS[direction])
            self.position += self.facing * LEVELS[self.level].player_speed * dt
        self.clamp()

    def draw(self, surface):
        if self.magnet_left > 0:
            field = pygame.Surface((MAGNET_RADIUS * 2, MAGNET_RADIUS * 2), pygame.SRCALPHA)
            center = (MAGNET_RADIUS, MAGNET_RADIUS)
            pygame.draw.circle(field, (103, 221, 243, 14), center, MAGNET_RADIUS)
            pygame.draw.circle(field, (103, 221, 243, 75), center, MAGNET_RADIUS, 2)
            for index in range(3):
                radius = round(MAGNET_RADIUS * ((self.magnet_left * .65 + index / 3) % 1))
                if radius > self.rect.width / 2:
                    pygame.draw.circle(field, (103, 221, 243, 100), center, radius, 2)
            surface.blit(field, self.position - pygame.Vector2(center))
        pygame.draw.ellipse(surface, (83, 65, 89), self.rect.move(0, 5))
        if self.dash_left > 0:
            pygame.draw.line(surface, CYAN, self.position - self.dash_direction * 45,
                             self.position, 8)
        surface.blit(self.images[self.level], self.rect)
        if self.shield_left > 0:
            pygame.draw.rect(surface, CYAN, self.rect.inflate(10, 10), 3, border_radius=12)
        if self.magnet_left > 0:
            pygame.draw.circle(surface, CYAN, self.rect.center, self.rect.width // 2 + 10, 2)


class Comida:
    """Food item travelling along one of twelve one-way lanes."""

    def __init__(self, kind, lane, level, images):
        self.kind = kind
        self.lane = lane
        self.image = images[kind]
        self.rect = self.image.get_rect()
        self.age = 0.0
        self.attracted = False
        # Even zero-based columns enter from the north; odd columns from the south.
        if lane < 6:
            down = lane % 2 == 0
            self.position = pygame.Vector2(AREA.left + (lane + .5) * LANE,
                                           -40 if down else HEIGHT + 40)
            self.direction = pygame.Vector2(0, 1 if down else -1)
        else:
            row = lane - 6
            right = row % 2 == 0
            self.position = pygame.Vector2(-40 if right else WIDTH + 40,
                                           AREA.top + (row + .5) * LANE)
            self.direction = pygame.Vector2(1 if right else -1, 0)
        self.speed = LEVELS[level].food_speed * (1.5 if kind == "golden_burger" else 1)
        self.rect.center = self.position

    def update(self, dt, level, magnet_target=None):
        self.age += dt
        # Existing objects accelerate too when the current level changes.
        self.speed = LEVELS[level].food_speed * (1.5 if self.kind == "golden_burger" else 1)
        self.attracted = False
        if magnet_target is not None and self.kind in MAGNET_FOODS:
            offset = pygame.Vector2(magnet_target) - self.position
            distance = offset.length()
            if distance <= MAGNET_RADIUS:
                self.attracted = True
                if distance > 0:
                    self.position += offset * (min(distance, self.speed * 1.8 * dt) / distance)
        if not self.attracted:
            self.position += self.direction * self.speed * dt
        self.rect.center = (round(self.position.x), round(self.position.y))

    def expired(self):
        return ((self.direction.x > 0 and self.rect.left > WIDTH)
                or (self.direction.x < 0 and self.rect.right < 0)
                or (self.direction.y > 0 and self.rect.top > HEIGHT)
                or (self.direction.y < 0 and self.rect.bottom < 0))

    def draw(self, surface):
        if self.kind == "golden_burger":
            # Pulse the halo, never the collision body: the reward stays readable.
            color = GOLD if int(self.age * 7) % 2 == 0 else (149, 111, 59)
            pygame.draw.circle(surface, color, self.rect.center, 25, 3)
        elif self.kind == "magnet_burger":
            radius = 24 + round(3 * math.sin(self.age * 6))
            pygame.draw.circle(surface, CYAN, self.rect.center, radius, 3)
        elif self.kind == "party_pizza":
            pygame.draw.circle(surface, PINK, self.rect.center, 25, 3)
            for index in range(6):
                angle = self.age * 2 + index * math.tau / 6
                point = self.position + pygame.Vector2(math.cos(angle), math.sin(angle)) * 30
                pygame.draw.circle(surface, GOLD if index % 2 else PAPER, point, 3)
        if self.attracted:
            pygame.draw.circle(surface, CYAN, self.rect.center, 21, 1)
        surface.blit(self.image, self.rect)


class Obstaculo(Comida):
    """Healthy food is a moving obstacle with a level-specific gram penalty."""

    def __init__(self, kind, lane, level, images):
        if kind not in ("tomato", "lettuce"):
            raise ValueError("Obstaculo requires healthy food")
        super().__init__(kind, lane, level, images)


class GameNode:
    """ROS node running the game in three phases: welcome, game and final."""

    def __init__(self):
        rospy.init_node('game_node')
        # Optional private parameters, e.g. `rosrun game_pr game_node.py _seed:=7`.
        seed = rospy.get_param('~seed', None)
        self.move_impulse = float(rospy.get_param('~move_impulse', 0.30))
        self.final_screen_seconds = float(rospy.get_param('~final_screen_seconds', 12.0))
        self.assets_dir = find_assets_dir(str(rospy.get_param('~assets_dir', '')))

        # ROS state.
        self.user = None
        self.last_key = None
        self.pending_keys = []
        self.keys_lock = threading.Lock()  # callbacks run on rospy threads
        self.score = 0
        self.state_lock = threading.Lock()
        self.phase = None
        self.difficulty = "medium"
        self.completed_scores = {}
        self.player_color = 2
        self.next_color_check = 0.0
        rospy.set_param('~user_name', '')
        if not rospy.has_param('~change_player_color'):
            rospy.set_param('~change_player_color', self.player_color)

        # Game state (Pygame objects are created in welcome_phase).
        self.rng = random.Random(seed)
        self.fx_rng = random.Random(seed)
        self.screen = None
        self.clock = None
        self.fonts = {}
        self.images = {}
        self.graduate_image = None
        self.background = None
        self.custom_background = False
        self.player = None
        self.state = 'WAITING_USER'
        self.resume_state = 'playing'
        self.reason = ''
        self.session_best = 70000
        self.held = []               # arrow keys held in the Pygame window
        self.ros_direction = None    # last direction received from /keyboard_control
        self.ros_move_left = 0.0     # remaining seconds of that movement impulse

        self.user_sub = rospy.Subscriber('/user_information', GameUserMsg, self.user_callback)
        self.key_sub = rospy.Subscriber('/keyboard_control', String, self.key_callback)
        self.result_pub = rospy.Publisher('/result_information', Int64, queue_size=1, latch=True)
        self.difficulty_service = rospy.Service(
            '/difficulty', SetGameDifficulty, self.set_difficulty
        )
        self.score_service = rospy.Service('/user_score', GetUserScore, self.get_user_score)
        if self.assets_dir is None:
            rospy.loginfo("No assets/ folder found: using the built-in pixel art.")
        else:
            rospy.loginfo("Optional artwork folder: %s", self.assets_dir)
        rospy.loginfo("game_node started, waiting for user information.")

    # ------------------------------------------------------------------ ROS I/O
    def set_phase(self, phase):
        with self.state_lock:
            self.phase = phase
        rospy.set_param('~screen_param', phase)

    def set_difficulty(self, request):
        difficulty = request.change_difficulty
        with self.state_lock:
            if self.phase != "phase1" or difficulty not in DIFFICULTY_TIME_SCALE:
                return SetGameDifficultyResponse(success=False)
            self.difficulty = difficulty
        rospy.loginfo("Difficulty set to %s.", difficulty)
        return SetGameDifficultyResponse(success=True)

    def get_user_score(self, request):
        with self.state_lock:
            percentage = self.completed_scores.get(request.username, 0)
        return GetUserScoreResponse(score=percentage)

    def user_callback(self, msg):
        self.user = msg
        rospy.set_param('~user_name', msg.name)
        rospy.loginfo("User information received: %s (%s), age %d", msg.name, msg.username, msg.age)

    def key_callback(self, msg):
        command = msg.data.strip().upper()
        with self.keys_lock:
            self.last_key = command
            self.pending_keys.append(command)
        rospy.loginfo("Key received: %s", command)

    def take_commands(self):
        """Return and clear every command received since the previous frame."""
        with self.keys_lock:
            commands = self.pending_keys[:]
            self.pending_keys.clear()
        return commands

    # ------------------------------------------------------------- Pygame setup
    def init_display(self):
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption(CAPTION)
        self.clock = pygame.time.Clock()
        self.images = {kind: load_image(self.assets_dir, kind + ".png", (34, 34))
                       or pygame.transform.scale(pixel_sprite(kind), (34, 34))
                       for kind in FOOD_KINDS}
        self.graduate_image = (load_image(self.assets_dir, "manolo_graduate.png", (256, 320))
                               or pygame.transform.scale(graduate_sprite(), (256, 320)))
        self.background = load_image(self.assets_dir, "background.png", (WIDTH, HEIGHT))
        self.custom_background = self.background is not None
        if self.background is None:
            self.background = self.make_background()

    def window_events(self):
        """Read the Pygame window events (this also pumps the OS event queue).

        Returns the commands typed in the window, using control_node's names.
        """
        commands = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                commands.append('QUIT')
            elif event.type == getattr(pygame, 'WINDOWFOCUSLOST', -1):
                # Unlike game.py we do NOT auto-pause here: the control_node
                # terminal normally has the keyboard focus while playing.
                self.held.clear()
            elif event.type == pygame.KEYUP:
                command = PYGAME_COMMANDS.get(event.key)
                if command in self.held:
                    self.held.remove(command)
            elif event.type == pygame.KEYDOWN:
                command = PYGAME_COMMANDS.get(event.key)
                if self.state == 'welcome':
                    commands.append(command or 'ENTER')  # "press any key" to start
                elif command in DIRECTIONS:
                    if self.state == 'playing' and command not in self.held:
                        self.held.append(command)
                elif command is not None:
                    commands.append(command)
        return commands

    def font(self, size):
        if size not in self.fonts:
            try:
                if self.assets_dir is None:
                    raise OSError("no assets folder")
                self.fonts[size] = pygame.font.Font(str(self.assets_dir / "font.ttf"), size)
            except (OSError, pygame.error):
                # Pygame bundles this font, including on a fully offline machine.
                self.fonts[size] = pygame.font.Font(None, size)
        return self.fonts[size]

    def text(self, value, xy, size=24, color=PAPER, center=False, bicolor=False):
        font = self.font(size)
        face = font.render(str(value), False, color).convert_alpha()
        if bicolor:
            lower = font.render(str(value), False, RED).convert_alpha()
            half = face.get_height() // 2
            face.blit(lower, (0, half), (0, half, face.get_width(), face.get_height() - half))
        rect = face.get_rect(center=xy) if center else face.get_rect(topleft=xy)
        outline = font.render(str(value), False, INK)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            self.screen.blit(outline, rect.move(dx, dy))
        self.screen.blit(face, rect)

    def make_background(self):
        s = pygame.Surface((WIDTH, HEIGHT))
        s.fill(INK)
        # Vertical escalators and horizontal mall tiles form the central cross.
        pygame.draw.rect(s, (55, 63, 80), (AREA.x, 0, AREA.width, HEIGHT))
        for y in range(0, HEIGHT, 12):
            pygame.draw.line(s, (91, 99, 113), (AREA.left, y), (AREA.right, y), 2)
        for col in range(7):
            x = round(AREA.left + col * LANE)
            pygame.draw.line(s, CYAN if col % 2 == 0 else PINK, (x, 0), (x, HEIGHT), 2)
        for row in range(6):
            for x in range(0, WIDTH, 35):
                y = AREA.top + row * 70
                color = (164, 145, 126) if (x // 35 + row) % 2 else (178, 158, 135)
                pygame.draw.rect(s, color, (x + 1, y + 1, 33, 68))
        pygame.draw.rect(s, (207, 185, 155), AREA)
        for i in range(1, 6):
            x, y = AREA.left + i * 70, AREA.top + i * 70
            pygame.draw.line(s, (188, 165, 142), (x, AREA.top), (x, AREA.bottom))
            pygame.draw.line(s, (188, 165, 142), (AREA.left, y), (AREA.right, y))
        pygame.draw.rect(s, CYAN, AREA.inflate(8, 8), 2)
        for rect, color in ((pygame.Rect(28, 98, 330, 35), PINK),
                            (pygame.Rect(922, 98, 330, 35), MINT),
                            (pygame.Rect(28, 594, 330, 84), PINK),
                            (pygame.Rect(922, 594, 330, 84), CYAN)):
            pygame.draw.rect(s, (35, 30, 53), rect)
            pygame.draw.rect(s, color, rect, 2)
        # Direction markers are aligned with the actual twelve lane centers.
        for i in range(6):
            x, y = AREA.left + (i + .5) * LANE, AREA.top + (i + .5) * LANE
            down = i % 2 == 0
            self.arrow(s, (x, AREA.top - 13 if down else AREA.bottom + 13), (0, 1 if down else -1))
            self.arrow(s, (AREA.left - 16 if down else AREA.right + 16, y), (1 if down else -1, 0))
        return s

    @staticmethod
    def arrow(surface, position, direction):
        p, d = pygame.Vector2(position), pygame.Vector2(direction)
        n = pygame.Vector2(-d.y, d.x)
        pygame.draw.polygon(surface, INK, [p + d * 7, p - d * 5 + n * 5, p - d * 5 - n * 5])

    # --------------------------------------------------------------- game rules
    @property
    def config(self):
        return LEVELS[self.player.level]

    def reset(self):
        """Start a new campaign; only the session record survives a restart."""
        self.player = Jugador(self.assets_dir, self.player_color)
        self.lives = 3
        self.elapsed = 0.0
        self.bonus_used = False
        self.reason = ""
        self.resume_state = "playing"
        self.start_level(0)

    def start_level(self, index, retry=False):
        """Clear incoming hazards and prepare a safe checkpoint retry or new level."""
        self.player.level = index
        self.player.weight = LEVELS[index].start
        self.player.position.update(AREA.center)
        self.player.resize()
        self.player.reset_abilities()
        self.food, self.popups = [], []
        self.stop_movement()
        self.combo = 0
        self.spawn_in = .15
        self.golden_in = self.rng.uniform(10, 15)
        self.wave_in = self.rng.uniform(11, 17)
        self.wave_warning = 0.0
        self.wave_lanes = []
        self.shield_in = self.rng.uniform(14, 20)
        self.magnet_in = self.rng.uniform(4, 6) if index >= MAGNET_LEVEL else 0.0
        self.party_in = self.rng.uniform(12, 15) if index >= PARTY_LEVEL else 0.0
        self.remaining = self.config.seconds * DIFFICULTY_TIME_SCALE[self.difficulty]
        awarded = index == 1 and not self.bonus_used
        if awarded:
            self.remaining += 8
            self.bonus_used = True
        self.banner = "REACH %s KG!" % kg(self.config.target)
        self.banner_time = 2.0
        self.intro_caption = ("LIFE LOST / TRY AGAIN" if retry else
                              "TIME BONUS +8 SEC" if awarded else "GET READY")
        self.animation_time = 0.0
        self.state = "level_intro"
        rospy.loginfo("Level %d/%d %s: %s kg -> %s kg, %d lives.", index + 1, len(LEVELS),
                      "retry" if retry else "start", kg(self.config.start),
                      kg(self.config.target), self.lives)
        self.avalanche = []
        for _ in range(85):
            icon = self.fx_rng.choice([self.images[kind] for kind in
                                       ("burger", "pizza", "golden_burger", "tomato", "lettuce")])
            side = self.fx_rng.randint(38, 90)
            self.avalanche.append((pygame.transform.scale(icon, (side, side)),
                                   self.fx_rng.uniform(-100, WIDTH),
                                   self.fx_rng.uniform(-HEIGHT, HEIGHT),
                                   self.fx_rng.uniform(190, 480),
                                   self.fx_rng.uniform(-90, 90)))

    def stop_movement(self):
        self.held.clear()
        self.ros_direction = None
        self.ros_move_left = 0.0

    def active_direction(self):
        """The ROS impulse wins while it lasts; otherwise use keys held in the window."""
        if self.ros_move_left > 0 and self.ros_direction:
            return self.ros_direction
        return self.held[-1] if self.held else None

    def lose_life(self, reason):
        self.lives -= 1
        rospy.loginfo("Life lost (%s). Lives left: %d.", reason, self.lives)
        if self.lives <= 0:
            self.finish(reason)
        else:
            self.start_level(self.player.level, retry=True)

    def start_explosion(self):
        """Inflate Manolo, then burst his sprite into colorful cartoon confetti."""
        self.state = "exploding"
        self.animation_time = 0.0
        self.stop_movement()
        self.explosion_origin = self.player.position.copy()
        self.shards = []
        sprite = self.player.images[self.player.level]
        for y in range(0, sprite.get_height(), 10):
            for x in range(0, sprite.get_width(), 10):
                region = pygame.Rect(x, y, min(10, sprite.get_width() - x),
                                     min(10, sprite.get_height() - y))
                shard = sprite.subsurface(region).copy()
                angle = self.fx_rng.uniform(0, math.tau)
                speed = self.fx_rng.uniform(100, 410)
                velocity = pygame.Vector2(math.cos(angle), math.sin(angle)) * speed
                offset = pygame.Vector2(x - sprite.get_width() / 2, y - sprite.get_height() / 2)
                self.shards.append((shard, offset, velocity))

    def spawn(self, golden=False, kind=None, lane=None):
        if kind == "magnet_burger" and (self.player.level < MAGNET_LEVEL
                                        or self.player.magnet_left > 0
                                        or any(f.kind == "magnet_burger" for f in self.food)):
            return False
        if kind == "party_pizza" and (self.player.level < PARTY_LEVEL
                                      or self.player.party_left > 0
                                      or any(f.kind == "party_pizza" for f in self.food)):
            return False
        lane = self.rng.randrange(12) if lane is None else lane
        if kind is None:
            if golden:
                kind = "golden_burger"
            elif self.rng.random() < LEVELS[self.player.level].healthy_chance:
                kind = self.rng.choice(("tomato", "lettuce"))
            else:
                kind = self.rng.choice(("burger", "pizza"))
        if (self.player.level >= PARTY_LEVEL and self.player.party_left > 0
                and kind in ("tomato", "lettuce")):
            # This also turns scheduled veggie waves into edible food.
            kind = self.rng.choice(("burger", "pizza"))
        cls = Obstaculo if kind in ("tomato", "lettuce") else Comida
        item = cls(kind, lane, self.player.level, self.images)
        # Avoid stacking successive spawns in the same entry lane.
        if any(f.lane == lane and f.position.distance_to(item.position) < 70 for f in self.food):
            return False
        self.food.append(item)
        return True

    def finish(self, reason):
        self.reason = reason
        self.state = "end"
        self.session_best = max(self.session_best, self.player.maximum)
        self.stop_movement()

    def convert_vegetables(self):
        """Replace hazards in place without changing their travel or awarding points."""
        converted = []
        for item in self.food:
            if isinstance(item, Obstaculo):
                replacement = Comida(self.rng.choice(("burger", "pizza")), item.lane,
                                     self.player.level, self.images)
                replacement.position = item.position.copy()
                replacement.direction = item.direction.copy()
                replacement.rect.center = item.rect.center
                replacement.age = item.age
                converted.append(replacement)
            else:
                converted.append(item)
        self.food = converted

    def collect(self, item):
        """Apply gram rewards once and stop collisions at a level boundary."""
        if self.state != "playing":
            return
        if item.kind == "shield":
            # Capacity is one; an extra pickup does not stack or extend it.
            if self.player.shield_left <= 0:
                self.player.shield_left = 12.0
                self.banner, self.banner_time = "SHIELD READY / 12 SEC", 1.4
            return
        if item.kind == "magnet_burger":
            if self.player.level < MAGNET_LEVEL:
                return
            self.player.magnet_left = MAGNET_SECONDS
            self.banner, self.banner_time = "MAGNET ON! / 8 SEC", 2.0
        elif item.kind == "party_pizza":
            if self.player.level < PARTY_LEVEL:
                return
            self.player.party_left = PARTY_SECONDS
            self.convert_vegetables()
            self.banner, self.banner_time = "PIZZA PARTY! / ALL FOOD, 8 SEC", 2.0
        if isinstance(item, Obstaculo):
            if self.player.shield_left > 0:
                self.player.shield_left = 0
                self.banner, self.banner_time = "SHIELD BLOCK!", 1.1
                return
            delta = -self.config.healthy
            self.combo = 0
        else:
            self.combo += 1
            third = self.combo == 3
            delta = (self.config.golden if item.kind == "golden_burger"
                     else self.config.junk * (2 if third else 1))
            if third:
                self.combo = 0
                if item.kind not in ("magnet_burger", "party_pizza"):
                    self.banner, self.banner_time = "COMBO COMPLETE!", 1.1
        self.player.weight += delta
        self.player.maximum = max(self.player.maximum, self.player.weight)
        self.score = int(self.player.maximum)
        self.popups.append(["%+d g" % delta, self.player.position.copy(), 1.1,
                            MINT if delta > 0 else RED])
        if self.player.weight >= self.config.target:
            if self.player.level == len(LEVELS) - 1:
                rospy.loginfo("Target weight of level 4 reached: Manolo graduates!")
                self.start_explosion()
            else:
                self.start_level(self.player.level + 1)
        elif self.player.weight <= self.config.floor:
            self.lose_life("weight")

    def update(self, dt):
        if self.state in ("level_intro", "exploding"):
            self.animation_time += dt
            if self.state == "level_intro" and self.animation_time >= INTRO_SECONDS:
                self.state = "playing"
            elif self.state == "exploding" and self.animation_time >= EXPLOSION_SECONDS:
                self.finish("victory")
            return
        if self.state != "playing":
            return
        # The countdown uses real elapsed time; stalls cannot extend a run.
        self.remaining = max(0, self.remaining - dt)
        if self.remaining <= 0:
            self.lose_life("time")
            return
        self.elapsed += dt
        self.player.dash_cooldown = max(0, self.player.dash_cooldown - dt)
        self.player.shield_left = max(0, self.player.shield_left - dt)
        self.player.magnet_left = max(0, self.player.magnet_left - dt)
        self.player.party_left = max(0, self.player.party_left - dt)
        self.update_specials(dt)
        self.banner_time = max(0, self.banner_time - dt)
        self.spawn_in -= dt
        self.golden_in -= dt
        if self.spawn_in <= 0:
            self.spawn()
            self.spawn_in = self.config.spawn_seconds * (.75 if self.remaining <= 10 else 1)
        if self.golden_in <= 0:
            self.golden_in = self.rng.uniform(10, 15) if self.spawn(True) else .25
        # Small simulation steps prevent fast food tunnelling through Manolo.
        # Long OS stalls do not cause a huge, unplayable burst of spawns or motion.
        motion_dt = min(dt, .25)
        steps = max(1, math.ceil(motion_dt * 120))
        for _ in range(steps):
            step = motion_dt / steps
            # A ROS movement command lasts `move_impulse` seconds of game time.
            direction = self.active_direction()
            self.ros_move_left = max(0.0, self.ros_move_left - step)
            self.player.update(step, direction)
            for item in self.food[:]:
                # A party pickup replaces hazards during this same collision pass.
                if item not in self.food:
                    continue
                magnet_target = self.player.position if self.player.magnet_left > 0 else None
                item.update(step, self.player.level, magnet_target)
                if self.player.rect.colliderect(item.rect):
                    self.food.remove(item)
                    self.collect(item)
                    if self.state != "playing":
                        return
                elif item.expired():
                    self.food.remove(item)
        for popup in self.popups:
            popup[1].y -= 32 * dt
            popup[2] -= dt
        self.popups = [popup for popup in self.popups if popup[2] > 0]

    def update_specials(self, dt):
        if self.player.level >= MAGNET_LEVEL:
            self.magnet_in -= dt
            if self.magnet_in <= 0:
                self.magnet_in = (self.rng.uniform(14, 18)
                                  if self.spawn(kind="magnet_burger") else .5)
        if self.player.level >= PARTY_LEVEL:
            self.party_in -= dt
            if self.party_in <= 0:
                self.party_in = self.rng.uniform(18, 22) if self.spawn(kind="party_pizza") else .5
        self.shield_in -= dt
        if self.shield_in <= 0:
            if self.player.shield_left <= 0 and not any(f.kind == "shield" for f in self.food):
                self.spawn(kind="shield")
            self.shield_in = self.rng.uniform(20, 28)
        if self.wave_warning > 0:
            self.wave_warning = max(0, self.wave_warning - dt)
            if self.wave_warning == 0:
                for lane in self.wave_lanes:
                    self.spawn(kind=self.rng.choice(("tomato", "lettuce")), lane=lane)
                self.wave_lanes = []
        else:
            self.wave_in -= dt
            if self.wave_in <= 0:
                self.wave_lanes = self.rng.sample(range(12), 2 + self.player.level)
                self.wave_warning = 1.0
                self.wave_in = self.rng.uniform(11, 17)

    def handle_game_command(self, command):
        """Apply one /keyboard_control command (or window key) during the game phase."""
        if command == 'QUIT':
            rospy.loginfo("QUIT received: ending the run.")
            self.finish("quit")
        elif command == 'RESTART':
            rospy.loginfo("RESTART received: starting a new campaign.")
            self.reset()
        elif command == 'PAUSE':
            if self.state == "paused":
                self.state = self.resume_state
                rospy.loginfo("Game resumed.")
            elif self.state in ("playing", "level_intro", "exploding"):
                self.resume_state, self.state = self.state, "paused"
                rospy.loginfo("Game paused.")
            self.stop_movement()
        elif self.state != "playing":
            return
        elif command == 'SPACE':
            if self.player.dash(self.active_direction()):
                rospy.loginfo("Dash!")
        elif command in DIRECTIONS:
            # No key-release events over ROS: each press moves Manolo for a short,
            # fixed impulse. A new direction replaces the previous one at once.
            self.ros_direction = command
            self.ros_move_left = self.move_impulse

    # ---------------------------------------------------------------- rendering
    def draw_specials(self):
        if self.player.party_left > 0:
            pygame.draw.rect(self.screen, GOLD, AREA.inflate(18, 18), 3, border_radius=12)
        if self.wave_warning > 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            party_wave = self.player.party_left > self.wave_warning
            for lane in self.wave_lanes:
                rect = ((AREA.left + lane * 70, AREA.top, 70, AREA.height) if lane < 6
                        else (AREA.left, AREA.top + (lane - 6) * 70, AREA.width, 70))
                pygame.draw.rect(overlay, (255, 217, 103, 65) if party_wave
                                 else (255, 85, 45, 65), rect)
                pygame.draw.rect(overlay, GOLD, rect, 2)
            self.screen.blit(overlay, (0, 0))
            self.text("BURGER + PIZZA WAVE!" if party_wave else "VEGGIE WAVE INCOMING!",
                      (640, 113), 30, GOLD, True)
        if self.remaining <= 10:
            pulse = (math.sin(self.elapsed * math.tau * 1.5) + 1) / 2
            pygame.draw.rect(self.screen, (int(160 + 95 * pulse), 42, 65),
                             (3, 3, WIDTH - 6, HEIGHT - 6), 4 + round(pulse * 5))
            self.text("%02d" % math.ceil(self.remaining), (1100, 240), 100, RED, True)
            self.text("FINAL RUSH!", (1100, 302), 26, GOLD, True)

    def hud(self):
        pygame.draw.rect(self.screen, INK, (0, 0, WIDTH, 86))
        pygame.draw.line(self.screen, PURPLE, (26, 85), (1254, 85), 2)
        self.text("FOOD COURT", (28, 16), 38, PINK)
        self.text("MANOLO'S BIG BITE", (30, 53), 19, CYAN)
        self.text("WEIGHT / KG", (340, 12), 19)
        self.text(kg(self.player.weight), (338, 34), 43, MINT, bicolor=True)
        self.text("TIME LEFT", (530, 12), 19)
        self.text("%02d SEC" % math.ceil(self.remaining), (528, 34), 43,
                  MINT if self.remaining > 15 else RED, bicolor=True)
        self.text("LEVEL", (730, 12), 19)
        self.text("%d / 4" % (self.player.level + 1), (730, 38), 34, PURPLE)
        self.text("LIVES", (870, 12), 19)
        for index in range(3):
            x = 884 + index * 38
            color = RED if index < self.lives else (57, 47, 73)
            pygame.draw.polygon(self.screen, color, [(x - 13, 47), (x - 7, 41), (x, 45),
                                (x + 7, 41), (x + 13, 47), (x + 13, 53), (x, 65), (x - 13, 53)])
        self.text("JUNK COMBO", (1030, 12), 19)
        for index in range(3):
            pygame.draw.rect(self.screen, GOLD if index < self.combo else (57, 47, 73),
                             (1030 + 46 * index, 41, 36, 22))
        self.text("3RD = x2", (1176, 42), 16, GOLD)

    def draw_intro(self):
        t = self.animation_time
        for y in range(0, HEIGHT, 8):
            ratio = y / HEIGHT
            pygame.draw.rect(self.screen, (int(165 + 70 * ratio), int(35 + 75 * ratio), 30),
                             (0, y, WIDTH, 8))
        for sprite, x, y, speed, drift in self.avalanche:
            pos = ((x + drift * t) % (WIDTH + 100) - 50, (y + speed * t) % (HEIGHT + 160) - 100)
            rotated = pygame.transform.rotate(sprite, t * drift)
            self.screen.blit(rotated, rotated.get_rect(center=pos))
        shade = pygame.Surface((720, 306 if self.player.level >= PARTY_LEVEL else 278),
                               pygame.SRCALPHA)
        shade.fill((52, 15, 25, 225))
        self.screen.blit(shade, (280, 218))
        self.text(self.intro_caption, (640, 251), 27, GOLD, True)
        self.text("Level %d" % (self.player.level + 1), (640, 324), 100, PAPER, True)
        self.text("%s KG  >>>  %s KG" % (kg(self.config.start), kg(self.config.target)),
                  (640, 393), 38, GOLD, True)
        self.text("%.0f SECONDS   /   %d LIVES" % (self.remaining, self.lives),
                  (640, 450), 27, PAPER, True)
        if self.player.level >= MAGNET_LEVEL:
            self.text("SPECIAL: MAGNET BURGER / PULLS FOOD FOR 8 SEC", (640, 481), 21, CYAN, True)
        if self.player.level >= PARTY_LEVEL:
            self.text("PIZZA PARTY / VEGGIES BECOME BURGERS + PIZZA", (640, 507), 21, GOLD, True)

    def draw_explosion(self):
        t = self.animation_time
        center = self.explosion_origin
        if t < .45:
            sprite = self.player.images[self.player.level]
            side = round(sprite.get_width() * (1 + t * 1.8))
            self.screen.blit(pygame.transform.scale(sprite, (side, side)),
                             (center.x - side / 2, center.y - side / 2))
            return
        burst = t - .45
        # Expanding comic-book star and shockwave; no gore or external files.
        if burst < .65:
            radius = 45 + 170 * burst
            points = []
            for i in range(24):
                angle = i * math.tau / 24
                r = radius if i % 2 == 0 else radius * .53
                points.append(center + pygame.Vector2(math.cos(angle), math.sin(angle)) * r)
            pygame.draw.polygon(self.screen, GOLD, points)
        if burst < 1.4:
            pygame.draw.circle(self.screen, PINK, center, round(60 + 170 * burst), 4)
        for sprite, offset, velocity in self.shards:
            pos = center + offset + velocity * burst + pygame.Vector2(0, 100 * burst * burst)
            self.screen.blit(sprite, pos)
        self.text("BOOOM!", (640, 293), 90, GOLD, True)
        self.text("HE FINALLY GRADUATED IN ROBOTICS!", (640, 379), 40, MINT, True)

    def panel(self, title, subtitle, lines, action, footer="Q / ESC: QUIT"):
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((12, 9, 27, 215))
        self.screen.blit(veil, (0, 0))
        box = pygame.Rect(240, 116, 800, 502)
        pygame.draw.rect(self.screen, (32, 25, 48), box)
        pygame.draw.rect(self.screen, PURPLE, box, 3)
        pygame.draw.line(self.screen, PINK, (265, 120), (1015, 120), 4)
        self.text("FOOD COURT  /  RETRO ARCADE  /  ROS EDITION", (640, 156), 23, CYAN, True)
        self.text(title, (640, 211), 64, PINK, True)
        self.text(subtitle, (640, 257), 26, GOLD, True)
        for index, line in enumerate(lines):
            self.text(line, (640, 323 + index * 38), 26, PAPER, True)
        self.text(action, (640, 550), 29, MINT, True)
        self.text(footer, (640, 587), 19, MUTED, True)

    def draw_graduation(self, seconds_left):
        """Celebrate the four-level victory with Manolo holding his degree."""
        veil = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        veil.fill((12, 9, 27, 230))
        self.screen.blit(veil, (0, 0))
        box = pygame.Rect(200, 96, 880, 560)
        pygame.draw.rect(self.screen, (32, 25, 48), box)
        pygame.draw.rect(self.screen, PURPLE, box, 3)
        pygame.draw.line(self.screen, GOLD, (225, 100), (1055, 100), 4)
        self.text("HE FINALLY GRADUATED!", (640, 152), 54, PINK, True)
        self.text("IN ROBOTICS / ALL 4 LEVELS COMPLETED", (640, 204), 28, GOLD, True)
        # Fixed confetti keeps the celebration independent of gameplay timers.
        for index in range(26):
            x = 255 + (index * 97) % 355
            y = 258 + (index * 53) % 296
            color = (GOLD, PINK, CYAN, PURPLE)[index % 4]
            pygame.draw.rect(self.screen, color, (x, y, 4, 8))
        pygame.draw.ellipse(self.screen, (17, 13, 29), (312, 553, 240, 16))
        self.screen.blit(self.graduate_image, self.graduate_image.get_rect(midbottom=(435, 568)))
        self.text("MANOLO / GRADUATED!", (435, 582), 22, CYAN, True)
        diploma = pygame.Rect(648, 266, 360, 158)
        pygame.draw.rect(self.screen, PAPER, diploma)
        pygame.draw.rect(self.screen, GOLD, diploma, 4)
        pygame.draw.rect(self.screen, (157, 114, 71), diploma.inflate(-18, -18), 1)
        # Plain ink on parchment keeps the small certificate lettering legible.
        for value, size, color, position in (
                ("BACHELOR'S DEGREE", 23, INK, (828, 295)),
                ("ROBOTICS", 42, (100, 47, 147), (828, 338)),
                (self.player_label().upper(), 26, INK, (828, 382))):
            face = self.font(size).render(value, False, color)
            self.screen.blit(face, face.get_rect(center=position))
        pygame.draw.polygon(self.screen, RED, [(962, 387), (974, 387),
                                              (980, 414), (968, 408), (957, 414)])
        pygame.draw.circle(self.screen, PINK, (968, 386), 12)
        pygame.draw.circle(self.screen, GOLD, (968, 386), 6)
        self.text("Final weight: %s kg" % kg(self.player.weight), (666, 444), 23, PAPER)
        self.text("Peak weight: %s kg" % kg(self.player.maximum), (666, 472), 23, MINT)
        self.text("Time left: %.1f s" % self.remaining, (666, 500), 23, PAPER)
        self.text("Score sent: %d (/result_information)" % self.score, (666, 528), 23, GOLD)
        self.text("ENTER / SPACE: CLOSE     Q: QUIT", (640, 610), 26, MINT, True)
        self.text("Closing automatically in %d s" % math.ceil(seconds_left),
                  (640, 639), 18, MUTED, True)

    def update_player_color(self):
        now = time.monotonic()
        if now < self.next_color_check:
            return
        self.next_color_check = now + 0.25
        color = rospy.get_param('~change_player_color', 2)
        if type(color) is int and color in PLAYER_SHIRTS and color != self.player_color:
            self.player.set_color(color)
            self.player_color = color

    def draw_game(self):
        """Draw the arena, food, Manolo, HUD and the overlays of the current state."""
        self.update_player_color()
        self.screen.blit(self.background, (0, 0))
        if not self.custom_background:
            self.text("NEON BURGERS", (193, 116), 25, PINK, True)
            self.text("FRESH MARKET", (1087, 116), 25, MINT, True)
            self.text("OPEN LATE / EAT BIG", (193, 618), 25, GOLD, True)
            self.text("PLAYER: %s" % self.player_label().upper(), (193, 650), 21, PAPER, True)
            self.text("ARROWS: MOVE / SPACE: DASH", (1087, 618), 22, CYAN, True)
            self.text("P: PAUSE   R: RESTART   Q: QUIT", (1087, 650), 21, PAPER, True)
        for item in sorted(self.food, key=lambda food: food.rect.centery):
            item.draw(self.screen)
        if self.state != "exploding" and not (self.state == "paused"
                                              and self.resume_state == "exploding"):
            self.player.draw(self.screen)
        for label, pos, life, color in self.popups:
            self.text(label, (pos.x, pos.y - 40), 28, color, True)
        self.hud()
        dash_label = ("READY" if self.player.dash_cooldown <= 0
                      else "%.1fs" % self.player.dash_cooldown)
        self.text("SPACE / DASH: %s" % dash_label, (30, 575), 20, CYAN)
        shield_label = ("%.1fs" % self.player.shield_left if self.player.shield_left > 0
                        else "NONE")
        self.text("SHIELD: %s" % shield_label, (1020, 575), 20, CYAN)
        if self.player.level >= MAGNET_LEVEL:
            self.screen.blit(self.images["magnet_burger"], (30, 509))
            magnet_label = ("MAGNET: %.1fs" % self.player.magnet_left
                            if self.player.magnet_left > 0 else "FIND THE MAGNET BURGER!")
            self.text(magnet_label, (76, 516), 23, CYAN)
            self.text("PULLS BURGERS + PIZZA FOR 8 SEC", (30, 550), 20, CYAN)
        if self.player.level >= PARTY_LEVEL:
            self.screen.blit(self.images["party_pizza"], (932, 509))
            party_label = ("PIZZA PARTY: %.1fs" % self.player.party_left
                           if self.player.party_left > 0 else "FIND THE PARTY PIZZA!")
            self.text(party_label, (978, 516), 23, GOLD)
            self.text("VEGGIES -> BURGERS + PIZZA / 8 SEC", (932, 550), 19, GOLD)
        self.text("MIN %s KG" % kg(self.config.floor), (431, 614), 18, RED)
        self.text("GOAL %s KG" % kg(self.config.target), (717, 614), 18, MINT)
        pygame.draw.rect(self.screen, (58, 46, 72), (430, 641, 420, 12))
        progress = ((self.player.weight - self.config.start)
                    / (self.config.target - self.config.start))
        pygame.draw.rect(self.screen, PURPLE,
                         (430, 641, round(420 * max(0, min(1, progress))), 12))
        self.text("JUNK +%d g   /   VEG -%d g   /   GOLD +%d g"
                  % (self.config.junk, self.config.healthy, self.config.golden),
                  (640, 696), 22, PAPER, True)
        if self.state == "playing":
            self.draw_specials()
        if self.state == "level_intro":
            self.draw_intro()
        elif self.state == "exploding":
            self.draw_explosion()
        if self.banner_time > 0 and self.state == "playing" and self.wave_warning <= 0:
            self.text(self.banner, (640, 113), 29, GOLD, True)
        if self.state == "paused":
            self.panel("TAKE A BREATHER", "GAME PAUSED",
                       ["The timer is paused.", "Keep an eye on the alternating lanes."],
                       "PRESS P TO RESUME")

    def draw_welcome(self):
        self.draw_game()
        if self.user is None:
            self.panel("MANOLO'S BIG BITE", "WAITING FOR THE PLAYER PROFILE...",
                       ["Run info_user_node and enter your name,",
                        "username and age in its terminal.",
                        "Listening on /user_information"],
                       "THE GAME STARTS AFTER YOUR PROFILE ARRIVES")
            return
        self.panel("MANOLO'S BIG BITE", "WELCOME, %s!" % self.user.name.upper(),
                   ["Player: %s   /   Age: %d" % (self.user.username, self.user.age),
                    "ARROWS: move Manolo (each press = short step).",
                    "SPACE: dash (4s recharge). Blue shield blocks one hit.",
                    "Levels 3 + 4: MAGNET pulls food. PARTY transforms veggies.",
                    "Reach 200 kg in Level 4 to graduate! 3 lives, 4 levels."],
                   "PRESS ANY KEY IN THE CONTROL TERMINAL TO START")

    def draw_final(self, seconds_left):
        self.draw_game()
        if self.reason == "victory":
            self.draw_graduation(seconds_left)
            return
        subtitle = {"time": "NO LIVES LEFT / TIME RAN OUT",
                    "weight": "NO LIVES LEFT / MINIMUM WEIGHT REACHED",
                    "quit": "RUN ENDED BY THE PLAYER"}.get(self.reason, "RUN ENDED")
        self.panel("GAME OVER", subtitle,
                   ["Player: %s" % self.player_label(),
                    "FINAL SCORE / PEAK WEIGHT: %s KG" % kg(self.player.maximum),
                    "Finishing weight: %s kg" % kg(self.player.weight),
                    "Score %d published on /result_information" % self.score],
                   "ENTER / SPACE / Q: CLOSE",
                   "Closing automatically in %d s" % math.ceil(seconds_left))

    def player_label(self):
        return self.user.username if self.user is not None else "Manolo"

    def present(self):
        pygame.display.flip()
        return self.clock.tick(FPS) / 1000.0

    # ------------------------------------------------------------------- phases
    def welcome_phase(self):
        """Phase 1: open the window, wait for the profile and greet the player."""
        rospy.loginfo("Welcome phase started.")
        self.init_display()
        self.reset()
        self.state = "welcome"
        self.set_phase("phase1")
        greeted = False
        while not rospy.is_shutdown():
            commands = self.window_events() + self.take_commands()
            if self.user is not None and not greeted:
                greeted = True
                commands = []  # keys sent before the greeting must not skip it
                rospy.loginfo("Hello %s (%s)! Press any key to start.",
                              self.user.name, self.user.username)
            if 'QUIT' in commands:
                self.set_phase("phase3")
                rospy.loginfo("QUIT received on the welcome screen.")
                self.finish("quit")
                return
            if greeted and commands:
                break
            self.draw_welcome()
            self.present()
        self.set_phase("phase2")
        self.reset()  # fresh campaign and timers once the player is ready

    def game_phase(self):
        """Phase 2: run the 60 FPS game loop driven by /keyboard_control."""
        rospy.loginfo("Game phase started.")
        while not rospy.is_shutdown() and self.state != "end":
            previous_state = self.state
            for command in self.window_events() + self.take_commands():
                self.handle_game_command(command)
                if self.state == "end":
                    break
            dt = self.clock.tick(FPS) / 1000.0
            # Discard pause time on the exact frame a run resumes (as in game.py).
            self.update(dt if previous_state == self.state else 0)
            self.score = int(self.player.maximum)
            if self.state != "end":
                self.draw_game()
                pygame.display.flip()

    def final_phase(self):
        """Phase 3: compute and publish the score, then show the end screen."""
        self.set_phase("phase3")
        rospy.loginfo("Final phase reached, calculating score.")
        self.score = int(self.player.maximum)  # peak weight, in grams
        start = LEVELS[0].start
        target = LEVELS[-1].target
        percentage = round(100 * (self.score - start) / (target - start))
        if self.user is not None:
            with self.state_lock:
                self.completed_scores[self.user.username] = max(0, min(100, percentage))
        self.result_pub.publish(Int64(data=self.score))
        rospy.loginfo("Run ended (%s). Peak weight %s kg -> final score %d published on "
                      "/result_information.", self.reason or "unknown",
                      kg(self.score), self.score)
        seconds_left = self.final_screen_seconds
        self.take_commands()  # ignore keys sent while the game was ending
        while not rospy.is_shutdown() and seconds_left > 0:
            commands = self.window_events() + self.take_commands()
            if any(c in ('ENTER', 'SPACE', 'QUIT') for c in commands):
                break
            self.draw_final(seconds_left)
            seconds_left -= self.present()
        self.close_display()
        rospy.loginfo("Game window closed. game_node keeps the result latched; Ctrl+C to exit.")

    def close_display(self):
        if pygame.get_init():
            pygame.quit()
        self.screen = None

    def run(self):
        try:
            self.welcome_phase()
            if rospy.is_shutdown():
                return
            self.game_phase()
            if rospy.is_shutdown():
                return
            self.final_phase()
            rospy.spin()
        finally:
            self.close_display()


if __name__ == '__main__':
    try:
        GameNode().run()
    except rospy.ROSInterruptException:
        pass

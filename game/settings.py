"""Глобальные константы игры: размеры, физика, баланс, пути, клавиши."""
from pathlib import Path

import arcade

# --- пути --------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
IMG_DIR = BASE_DIR / "assets" / "images"
SND_DIR = BASE_DIR / "assets" / "sounds"
DATA_DIR = BASE_DIR / "data"
RECORDS_FILE = DATA_DIR / "records.json"

# --- окно --------------------------------------------------------------
SCREEN_W = 1000
SCREEN_H = 640
TITLE = "Neon Courier"
FONT = ("Arial", "Calibri", "Tahoma", "DejaVu Sans")

# --- мир ---------------------------------------------------------------
TILE = 48
LEVEL_ROWS = 14           # высота всех уровней в тайлах
WORLD_H = TILE * LEVEL_ROWS

# --- физика игрока (единицы: пиксели за кадр при 60 FPS) ----------------
GRAVITY = 1.0
PLAYER_SPEED = 6.0
JUMP_SPEED = 20.0
COYOTE_TIME = 0.08        # «время койота»: можно прыгнуть сразу после схода с края
JUMP_BUFFER = 0.12        # буфер прыжка: нажатие чуть раньше приземления
STOMP_BOUNCE = 12.0

# --- боевая система ----------------------------------------------------
PLAYER_MAX_HP = 3
PLAYER_LIVES = 3
START_AMMO = 12
MAX_AMMO = 30
AMMO_PICKUP = 8
SHOOT_COOLDOWN = 0.28
BULLET_SPEED = 13.0
BULLET_TTL = 1.1
INVULN_TIME = 1.6
HURT_TIME = 0.30

# --- враги -------------------------------------------------------------
WALKER_SPEED = 1.6
FLYER_SPEED = 2.4
FLYER_SIGHT = 340.0
TURRET_RANGE = 520.0
TURRET_COOLDOWN = 1.7
ENEMY_BULLET_SPEED = 5.5
BOSS_HP = 12
BOSS_SPEED = 1.7
BOSS_COOLDOWN = 2.0
ACTIVE_RADIUS = 1300      # враги дальше от игрока не обновляются

# --- очки --------------------------------------------------------------
SCORE_CHIP = 10
SCORE_WALKER = 50
SCORE_FLYER = 75
SCORE_TURRET = 100
SCORE_BOSS = 500
SCORE_HP_BONUS = 50       # за каждую единицу здоровья в конце уровня
SCORE_TIME_BONUS = 5      # за каждую секунду, сэкономленную относительно «par»
SCORE_LEVEL = 200

# --- клавиши (словарь «действие -> клавиши») ----------------------------
KEY_BINDINGS = {
    "left": (arcade.key.LEFT, arcade.key.A),
    "right": (arcade.key.RIGHT, arcade.key.D),
    "jump": (arcade.key.UP, arcade.key.W),
    "shoot": (arcade.key.SPACE, arcade.key.X),
    "pause": (arcade.key.ESCAPE, arcade.key.P),
}
# обратная таблица «клавиша -> действие» для быстрого поиска
KEY_TO_ACTION = {k: action for action, keys in KEY_BINDINGS.items() for k in keys}

ACTION_HINTS = (
    ("Движение", "← → / A D"),
    ("Прыжок", "↑ / W"),
    ("Выстрел", "ПРОБЕЛ / X"),
    ("Пауза", "ESC / P"),
    ("Прыжок на врага сверху", "наносит урон"),
)

# --- цвета -------------------------------------------------------------
C_TEXT = (235, 242, 255, 255)
C_ACCENT = (0, 230, 200, 255)
C_WARN = (255, 190, 70, 255)
C_BAD = (255, 90, 100, 255)
C_DIM = (150, 165, 190, 255)
C_PANEL = (8, 12, 28, 215)

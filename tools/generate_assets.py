"""Генератор графических и звуковых ресурсов игры «Neon Courier».

Все спрайты рисуются программно с помощью библиотеки Pillow (с 4-кратным
суперсэмплингом для сглаживания) и сохраняются в каталог assets/images.
Звуковые эффекты синтезируются стандартным модулем wave в assets/sounds.

Запуск:  python tools/generate_assets.py
Ресурсы уже включены в проект, скрипт нужен для их воспроизведения/правки.
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "assets" / "images"
SND = ROOT / "assets" / "sounds"
IMG.mkdir(parents=True, exist_ok=True)
SND.mkdir(parents=True, exist_ok=True)

SS = 4  # коэффициент суперсэмплинга

# Палитра
CYAN = (0, 205, 235, 255)
CYAN_D = (0, 140, 175, 255)
NAVY = (28, 36, 60, 255)
NAVY_L = (52, 64, 98, 255)
ORANGE = (255, 150, 40, 255)
ORANGE_D = (200, 100, 20, 255)
GREEN = (60, 255, 190, 255)
RED = (235, 70, 80, 255)
RED_D = (150, 30, 50, 255)
PURPLE = (170, 90, 240, 255)
PURPLE_D = (100, 50, 160, 255)
YELLOW = (255, 225, 70, 255)
WHITE = (240, 245, 255, 255)
GREY = (130, 140, 160, 255)
GREY_D = (70, 78, 98, 255)


class Canvas:
    """Холст с суперсэмплингом: рисуем в координатах итогового спрайта."""

    def __init__(self, w: int, h: int, solid_box: bool = True):
        self.w, self.h = w, h
        # Практически невидимая подложка (alpha=1) задаёт прямоугольный хитбокс,
        # одинаковый для всех кадров анимации.
        bg = (0, 0, 0, 1) if solid_box else (0, 0, 0, 0)
        self.img = Image.new("RGBA", (w * SS, h * SS), bg)
        self.d = ImageDraw.Draw(self.img)

    def _s(self, box):
        return [int(round(v * SS)) for v in box]

    def rect(self, box, fill, outline=None, r=0, width=1):
        b = self._s(box)
        if r:
            self.d.rounded_rectangle(b, radius=int(r * SS), fill=fill,
                                     outline=outline, width=int(width * SS))
        else:
            self.d.rectangle(b, fill=fill, outline=outline, width=int(width * SS))

    def ellipse(self, box, fill, outline=None, width=1):
        self.d.ellipse(self._s(box), fill=fill, outline=outline, width=int(width * SS))

    def poly(self, pts, fill, outline=None):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill, outline=outline)

    def line(self, pts, fill, width=1):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=fill, width=int(width * SS))

    def arc(self, box, a0, a1, fill, width=1):
        self.d.arc(self._s(box), a0, a1, fill=fill, width=int(width * SS))

    def result(self) -> Image.Image:
        return self.img.resize((self.w, self.h), Image.LANCZOS)


def save(img: Image.Image, name: str, mirror: bool = False):
    """Сохраняет картинку; при mirror=True создаёт пару *_r / *_l."""
    if mirror:
        img.save(IMG / f"{name}_r.png")
        ImageOps.mirror(img).save(IMG / f"{name}_l.png")
    else:
        img.save(IMG / f"{name}.png")


def tint(img: Image.Image, color, amount=0.5) -> Image.Image:
    """Подкрашивает непрозрачные пиксели (эффект урона / вспышки)."""
    r, g, b, a = img.split()
    overlay = Image.new("RGBA", img.size, color)
    mixed = Image.blend(img, overlay, amount)
    mixed.putalpha(a)
    return mixed


# ---------------------------------------------------------------- игрок
def draw_player(state: str, frame: int) -> Image.Image:
    c = Canvas(36, 54)
    bob = 1 if (state == "idle" and frame == 1) else 0
    # ноги
    if state == "run":
        off = [(-5, 5), (0, 0), (5, -5), (0, 0)][frame]
        lx, rx = 12 + off[0] * 0.5, 20 + off[1] * 0.5
        lh, rh = 12 - abs(off[0]) * 0.3, 12 - abs(off[1]) * 0.3
    elif state in ("jump", "fall"):
        lx, rx, lh, rh = 11, 21, 8, 10
    else:
        lx, rx, lh, rh = 12, 20, 12, 12
    c.rect((lx - 3, 54 - 3 - lh, lx + 3, 51), NAVY_L, r=1.5)
    c.rect((rx - 3, 54 - 3 - rh, rx + 3, 51), NAVY, r=1.5)
    c.rect((lx - 4, 49, lx + 4, 54), GREY_D, r=1.5)
    c.rect((rx - 4, 49, rx + 4, 54), GREY_D, r=1.5)
    # рюкзак
    c.rect((3, 20 + bob, 12, 38 + bob), ORANGE_D, r=2)
    c.rect((5, 23 + bob, 10, 30 + bob), ORANGE, r=1)
    # корпус
    c.rect((9, 19 + bob, 28, 40), CYAN_D, r=4)
    c.rect((10, 19 + bob, 27, 37), CYAN, r=4)
    c.rect((14, 28 + bob, 23, 31 + bob), WHITE, r=1)
    # руки
    if state == "fall":
        c.rect((22, 14, 27, 28), CYAN_D, r=2)
    elif state == "run":
        a = [(-3, 3), (0, 0), (3, -3), (0, 0)][frame][0]
        c.rect((20 + a, 24, 26 + a, 36), CYAN_D, r=2)
    else:
        c.rect((21, 25 + bob, 27, 37 + bob), CYAN_D, r=2)
    # голова
    c.rect((8, 3 + bob, 29, 21 + bob), NAVY, r=5)
    c.rect((9, 4 + bob, 28, 20 + bob), NAVY_L, outline=None, r=5)
    visor = RED if state == "hurt" else GREEN
    c.rect((15, 8 + bob, 28, 14 + bob), visor, r=2.5)
    c.rect((17, 9 + bob, 21, 11 + bob), WHITE, r=1)
    # антенна
    c.line([(18, 3 + bob), (18, 0 + bob)], GREY, width=1)
    c.ellipse((16.5, -0.5 + bob, 19.5, 2.5 + bob), ORANGE)
    img = c.result()
    if state == "hurt":
        img = tint(img, (255, 60, 60, 255), 0.45)
    return img


# ------------------------------------------------------------- противники
def draw_walker(frame: int) -> Image.Image:
    c = Canvas(44, 36)
    lift = [0, 2, 0, 2][frame]
    # колёса/ножки
    c.ellipse((6, 26, 17, 36), GREY_D)
    c.ellipse((27, 26, 38, 36), GREY_D)
    c.ellipse((9, 29 - lift * 0.3, 14, 34 - lift * 0.3), GREY)
    c.ellipse((30, 29 - lift * 0.3, 35, 34 - lift * 0.3), GREY)
    # корпус
    c.rect((4, 8 + lift * 0.5, 40, 30), RED_D, r=7)
    c.rect((5, 8 + lift * 0.5, 39, 27), RED, r=7)
    # «глаз» смотрит вправо
    c.rect((22, 12 + lift * 0.5, 37, 21 + lift * 0.5), NAVY, r=3)
    c.ellipse((28, 13 + lift * 0.5, 36, 20 + lift * 0.5), YELLOW)
    c.ellipse((32, 15 + lift * 0.5, 35, 18 + lift * 0.5), NAVY)
    # шип сверху
    c.poly([(14, 8 + lift * 0.5), (20, 0), (26, 8 + lift * 0.5)], GREY)
    return c.result()


def draw_flyer(frame: int) -> Image.Image:
    c = Canvas(44, 36)
    # пропеллер
    span = [16, 8][frame % 2]
    c.line([(22, 6), (22, 12)], GREY, width=2)
    c.rect((22 - span, 3, 22 + span, 6), GREY, r=1.5)
    # корпус
    c.ellipse((5, 11, 39, 33), PURPLE_D)
    c.ellipse((6, 11, 38, 30), PURPLE)
    c.ellipse((20, 15, 35, 27), NAVY)
    c.ellipse((25, 17, 33, 25), RED)
    c.ellipse((28, 19, 31, 22), WHITE)
    # пушка снизу
    c.rect((17, 29, 27, 35), GREY_D, r=2)
    return c.result()


def draw_turret(frame: int) -> Image.Image:
    c = Canvas(40, 40)
    c.rect((4, 28, 36, 40), GREY_D, r=3)
    c.rect((8, 24, 32, 31), GREY, r=3)
    c.ellipse((8, 8, 32, 32), RED_D)
    c.ellipse((9, 8, 31, 29), RED)
    barrel = 14 if frame else 10
    c.rect((20, 15, 40, 23), NAVY, r=2)
    c.rect((barrel + 20, 16, 40, 22), GREY_D, r=1)
    glow = YELLOW if frame else (255, 120, 80, 255)
    c.ellipse((14, 14, 22, 22), glow)
    return c.result()


def draw_boss(frame: int, flash: bool = False) -> Image.Image:
    c = Canvas(90, 84)
    lift = [0, 3][frame]
    c.ellipse((8, 58, 34, 84), GREY_D)
    c.ellipse((54, 58, 80, 84), GREY_D)
    c.ellipse((14, 64, 28, 78), GREY)
    c.ellipse((60, 64, 74, 78), GREY)
    c.rect((6, 16 + lift, 84, 68), (90, 24, 40, 255), r=14)
    c.rect((8, 16 + lift, 82, 62), (215, 60, 70, 255), r=14)
    # броня-пластины
    for x in (16, 34, 52):
        c.rect((x, 24 + lift, x + 12, 56), (150, 36, 56, 255), r=3)
    # визор
    c.rect((46, 24 + lift, 80, 44 + lift), NAVY, r=6)
    c.ellipse((58, 26 + lift, 78, 42 + lift), YELLOW)
    c.ellipse((68, 30 + lift, 76, 38 + lift), RED)
    # рога
    c.poly([(18, 18 + lift), (26, 0), (36, 18 + lift)], ORANGE)
    c.poly([(48, 18 + lift), (58, 2), (66, 18 + lift)], ORANGE)
    # пушка
    c.rect((70, 46 + lift, 90, 58 + lift), GREY_D, r=3)
    img = c.result()
    if flash:
        img = tint(img, (255, 255, 255, 255), 0.65)
    return img


# --------------------------------------------------------------- снаряды
def draw_pbullet() -> Image.Image:
    c = Canvas(20, 10, solid_box=False)
    c.rect((0, 2, 20, 8), (0, 160, 220, 255), r=3)
    c.rect((2, 3, 18, 7), CYAN, r=2)
    c.rect((8, 4, 18, 6), WHITE, r=1)
    return c.result()


def draw_ebullet() -> Image.Image:
    c = Canvas(16, 16, solid_box=False)
    c.ellipse((0, 0, 16, 16), RED_D)
    c.ellipse((2, 2, 14, 14), RED)
    c.ellipse((5, 5, 11, 11), YELLOW)
    return c.result()


# ----------------------------------------------------------------- тайлы
def draw_ground_fill() -> Image.Image:
    c = Canvas(48, 48)
    c.rect((0, 0, 48, 48), (38, 42, 66, 255))
    rnd = random.Random(7)
    for _ in range(9):
        x, y = rnd.randint(2, 40), rnd.randint(2, 40)
        c.rect((x, y, x + rnd.randint(3, 7), y + 2), (52, 58, 90, 255))
    c.rect((0, 0, 48, 48), None, outline=(24, 28, 48, 255), width=1)
    c.line([(0, 24), (48, 24)], (28, 32, 54, 255), width=1)
    c.line([(24, 0), (24, 24)], (28, 32, 54, 255), width=1)
    c.line([(12, 24), (12, 48)], (28, 32, 54, 255), width=1)
    c.line([(36, 24), (36, 48)], (28, 32, 54, 255), width=1)
    return c.result()


def draw_ground_top() -> Image.Image:
    img = draw_ground_fill()
    c = Canvas(48, 48)
    c.img.paste(img, (0, 0))
    c.d = ImageDraw.Draw(c.img)
    c.rect((0, 0, 48, 9), (0, 170, 200, 255))
    c.rect((0, 0, 48, 4), CYAN)
    for x in range(2, 48, 8):
        c.rect((x, 5, x + 4, 7), (0, 120, 150, 255))
    c.rect((0, 9, 48, 11), (20, 90, 120, 255))
    return c.result()


def draw_platform() -> Image.Image:
    c = Canvas(48, 48)
    c.rect((0, 0, 48, 48), (70, 80, 112, 255))
    c.rect((0, 0, 48, 8), ORANGE)
    for x in range(0, 48, 12):
        c.poly([(x, 0), (x + 6, 0), (x + 12, 8), (x + 6, 8)], (40, 40, 50, 255))
    c.rect((2, 12, 46, 46), (58, 66, 96, 255), outline=(36, 42, 66, 255), width=1.5)
    for x in (8, 40):
        for y in (18, 40):
            c.ellipse((x - 2, y - 2, x + 2, y + 2), GREY)
    c.line([(6, 29), (42, 29)], (44, 50, 78, 255), width=1.5)
    return c.result()


def draw_spikes() -> Image.Image:
    c = Canvas(48, 24)
    c.rect((0, 20, 48, 24), GREY_D)
    for i in range(4):
        x = i * 12
        c.poly([(x, 20), (x + 6, 1), (x + 12, 20)], (210, 215, 230, 255))
        c.poly([(x + 6, 1), (x + 12, 20), (x + 6, 20)], (150, 158, 180, 255))
        c.ellipse((x + 4.5, 0, x + 7.5, 3), RED)
    return c.result()


def draw_gate() -> Image.Image:
    c = Canvas(48, 48)
    c.rect((0, 0, 48, 48), (60, 30, 80, 255))
    c.rect((4, 0, 44, 48), (110, 50, 150, 255), outline=(40, 20, 60, 255), width=1.5)
    for y in (6, 20, 34):
        c.rect((8, y, 40, y + 4), (190, 120, 240, 255), r=1)
    c.rect((20, 0, 28, 48), (80, 36, 110, 255))
    c.ellipse((19, 18, 29, 28), YELLOW)
    return c.result()


# ---------------------------------------------------------------- предметы
def draw_chip(frame: int) -> Image.Image:
    c = Canvas(24, 24)
    widths = [10, 7, 3, 7][frame]
    cx = 12
    c.rect((cx - widths, 3, cx + widths, 21), (255, 200, 40, 255), r=3)
    if widths >= 5:
        c.rect((cx - widths + 2, 5, cx + widths - 2, 19), (255, 235, 120, 255), r=2)
        c.rect((cx - widths + 4, 9, cx + widths - 4, 11), (180, 120, 10, 255))
        c.rect((cx - widths + 4, 13, cx + widths - 4, 15), (180, 120, 10, 255))
    return c.result()


def draw_key(frame: int) -> Image.Image:
    c = Canvas(28, 28)
    dy = [0, -2][frame % 2]
    c.ellipse((3, 3 + dy, 15, 15 + dy), YELLOW)
    c.ellipse((6, 6 + dy, 12, 12 + dy), (0, 0, 0, 0))
    c.rect((13, 8 + dy, 27, 11 + dy), YELLOW)
    c.rect((21, 11 + dy, 24, 17 + dy), YELLOW)
    c.rect((25, 11 + dy, 27, 15 + dy), YELLOW)
    return c.result()


def draw_heart(full: bool) -> Image.Image:
    c = Canvas(32, 32, solid_box=False)
    col = RED if full else (60, 64, 84, 255)
    edge = RED_D if full else (36, 40, 58, 255)
    c.ellipse((2, 5, 17, 20), col, outline=edge, width=1)
    c.ellipse((15, 5, 30, 20), col, outline=edge, width=1)
    c.poly([(3, 15), (29, 15), (16, 30)], col, outline=edge)
    c.ellipse((4, 8, 9, 13), WHITE if full else (90, 94, 112, 255))
    return c.result()


def draw_health_pack() -> Image.Image:
    c = Canvas(28, 28)
    c.rect((2, 2, 26, 26), WHITE, outline=(120, 130, 150, 255), r=5, width=1)
    c.rect((11, 6, 17, 22), RED, r=1)
    c.rect((6, 11, 22, 17), RED, r=1)
    return c.result()


def draw_ammo() -> Image.Image:
    c = Canvas(28, 28)
    c.rect((3, 6, 25, 24), NAVY_L, outline=CYAN, r=4, width=1.5)
    for x in (7, 12, 17):
        c.rect((x, 9, x + 3, 21), CYAN, r=1)
        c.rect((x, 9, x + 3, 12), WHITE, r=1)
    return c.result()


def draw_checkpoint(active: bool) -> Image.Image:
    c = Canvas(32, 64)
    c.rect((14, 4, 18, 64), GREY, r=1)
    c.rect((8, 58, 24, 64), GREY_D, r=1)
    col = GREEN if active else (110, 70, 80, 255)
    c.poly([(18, 6), (32, 14), (18, 24)], col)
    if active:
        c.ellipse((12, 0, 20, 8), WHITE)
    return c.result()


def draw_exit(frame: int, locked: bool) -> Image.Image:
    c = Canvas(64, 96)
    c.rect((4, 4, 60, 96), GREY_D, r=14)
    c.rect((10, 10, 54, 96), NAVY, r=11)
    if locked:
        col = (120, 60, 70, 255)
        c.rect((14, 14, 50, 96), (50, 30, 40, 255), r=9)
        c.rect((22, 40, 42, 66), RED_D, r=3)
        c.rect((28, 46, 36, 58), (30, 10, 20, 255), r=2)
        c.arc((24, 28, 40, 48), 180, 360, RED, width=3)
    else:
        for i in range(5):
            r = 6 + i * 5 + (frame * 2) % 10 * 0.5
            col = (int(40 + i * 25), int(220 - i * 20), 255, 255)
            c.ellipse((32 - r * 0.8, 52 - r * 1.6 + 8, 32 + r * 0.8, 52 + r * 1.6 + 8),
                      None, outline=col, width=1.5)
        c.ellipse((26, 46, 38, 62), WHITE)
    return c.result()


# --------------------------------------------------------------------- UI
def draw_button(state: str) -> Image.Image:
    c = Canvas(300, 56, solid_box=False)
    if state == "hover":
        c.rect((0, 0, 300, 56), (0, 90, 130, 255), outline=GREEN, r=14, width=3)
        c.rect((6, 6, 294, 50), (0, 140, 170, 255), r=10)
    else:
        c.rect((0, 0, 300, 56), (24, 32, 62, 255), outline=CYAN_D, r=14, width=2)
        c.rect((6, 6, 294, 50), (36, 48, 88, 255), r=10)
    return c.result()


# ----------------------------------------------------------------- фоны
THEMES = {
    1: dict(top=(10, 14, 40), bot=(40, 70, 120), far=(24, 36, 78), glow=(0, 200, 230)),
    2: dict(top=(26, 10, 36), bot=(110, 50, 90), far=(52, 24, 66), glow=(255, 150, 60)),
    3: dict(top=(6, 8, 14), bot=(70, 20, 40), far=(36, 14, 28), glow=(255, 70, 80)),
}


def draw_background(level: int) -> Image.Image:
    t = THEMES[level]
    w, h = 1000, 640
    img = Image.new("RGBA", (w, h))
    px = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        col = tuple(int(t["top"][i] * (1 - k) + t["bot"][i] * k) for i in range(3)) + (255,)
        px.line([(0, y), (w, y)], fill=col)
    rnd = random.Random(level)
    for _ in range(110):
        x, y = rnd.randint(0, w), rnd.randint(0, int(h * 0.7))
        r = rnd.choice([1, 1, 1, 2])
        a = rnd.randint(110, 255)
        px.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))
    # «луна/планета»
    gx, gy = 780, 130
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((gx - 90, gy - 90, gx + 90, gy + 90), fill=t["glow"] + (70,))
    glow = glow.filter(ImageFilter.GaussianBlur(25))
    img = Image.alpha_composite(img, glow)
    px = ImageDraw.Draw(img)
    px.ellipse((gx - 46, gy - 46, gx + 46, gy + 46), fill=t["glow"] + (255,))
    px.ellipse((gx - 30, gy - 56, gx + 56, gy + 30), fill=t["top"] + (60,))
    return img


def draw_far_layer(level: int) -> Image.Image:
    """Силуэты станции/конструкций (параллакс-слой, бесшовный по X)."""
    t = THEMES[level]
    w, h = 1000, 640
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = ImageDraw.Draw(img)
    rnd = random.Random(100 + level)
    x = 0
    while x < w:
        bw = rnd.randint(50, 110)
        bh = rnd.randint(90, 260)
        col = t["far"] + (255,)
        px.rectangle((x, h - bh - 60, min(x + bw, w), h), fill=col)
        for wy in range(h - bh - 40, h - 70, 26):
            for wx in range(x + 8, min(x + bw - 10, w), 18):
                if rnd.random() < 0.35:
                    px.rectangle((wx, wy, wx + 6, wy + 10), fill=t["glow"] + (150,))
        if rnd.random() < 0.5:
            px.rectangle((x + bw // 2 - 2, h - bh - 100, x + bw // 2 + 2, h - bh - 60), fill=col)
        x += bw + rnd.randint(4, 30)
    # опорные «фермы» внизу
    px.rectangle((0, h - 60, w, h), fill=t["far"] + (255,))
    return img


# ----------------------------------------------------------------- звуки
def tone(path: Path, notes, volume=0.45, rate=22050):
    """notes: список (частота_начало, частота_конец, длительность_c, форма)."""
    frames = []
    phase = 0.0
    for f0, f1, dur, shape in notes:
        n = int(rate * dur)
        for i in range(n):
            k = i / max(1, n - 1)
            f = f0 + (f1 - f0) * k
            phase += 2 * math.pi * f / rate
            if shape == "sq":
                s = 1.0 if math.sin(phase) >= 0 else -1.0
            elif shape == "noise":
                s = random.uniform(-1, 1)
            else:
                s = math.sin(phase)
            env = (1 - k) ** 0.7 * min(1.0, i / 120)
            frames.append(int(s * env * volume * 32767))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", v) for v in frames))


def make_sounds():
    random.seed(3)
    tone(SND / "jump.wav", [(300, 620, 0.16, "sq")], 0.25)
    tone(SND / "shoot.wav", [(900, 300, 0.12, "sq")], 0.22)
    tone(SND / "chip.wav", [(880, 880, 0.05, "sine"), (1320, 1320, 0.09, "sine")], 0.4)
    tone(SND / "hit.wav", [(220, 80, 0.25, "noise")], 0.5)
    tone(SND / "enemy_die.wav", [(500, 90, 0.22, "sq")], 0.3)
    tone(SND / "pickup.wav", [(520, 520, 0.06, "sine"), (780, 780, 0.06, "sine"), (1040, 1040, 0.1, "sine")], 0.4)
    tone(SND / "checkpoint.wav", [(660, 660, 0.08, "sine"), (990, 990, 0.14, "sine")], 0.4)
    tone(SND / "gate.wav", [(120, 260, 0.35, "sq")], 0.3)
    tone(SND / "win.wav", [(523, 523, 0.12, "sine"), (659, 659, 0.12, "sine"),
                            (784, 784, 0.12, "sine"), (1047, 1047, 0.3, "sine")], 0.45)
    tone(SND / "lose.wav", [(400, 400, 0.15, "sine"), (300, 300, 0.15, "sine"),
                             (200, 100, 0.4, "sine")], 0.45)


# ------------------------------------------------------------------ main
def main():
    # игрок
    for state, n in (("idle", 2), ("run", 4), ("jump", 1), ("fall", 1), ("hurt", 1)):
        for i in range(n):
            save(draw_player(state, i), f"player_{state}_{i}", mirror=True)
    # враги
    for i in range(4):
        save(draw_walker(i), f"walker_walk_{i}", mirror=True)
    for i in range(2):
        save(draw_flyer(i), f"flyer_fly_{i}", mirror=True)
        save(draw_turret(i), f"turret_{'fire' if i else 'idle'}_0", mirror=True)
        save(draw_boss(i), f"boss_walk_{i}", mirror=True)
        save(draw_boss(i, flash=True), f"boss_hurt_{i}", mirror=True)
    # снаряды
    save(draw_pbullet(), "pbullet", mirror=True)
    save(draw_ebullet(), "ebullet")
    # тайлы
    save(draw_ground_fill(), "tile_fill")
    save(draw_ground_top(), "tile_top")
    save(draw_platform(), "tile_platform")
    save(draw_spikes(), "spikes")
    save(draw_gate(), "gate")
    # предметы
    for i in range(4):
        save(draw_chip(i), f"chip_{i}")
    for i in range(2):
        save(draw_key(i), f"key_{i}")
    save(draw_heart(True), "heart_full")
    save(draw_heart(False), "heart_empty")
    save(draw_health_pack(), "health_0")
    save(draw_ammo(), "ammo_0")
    save(draw_checkpoint(False), "checkpoint_off_0")
    save(draw_checkpoint(True), "checkpoint_on_0")
    for i in range(4):
        save(draw_exit(i, False), f"exit_open_{i}")
    save(draw_exit(0, True), "exit_locked_0")
    # интерфейс
    save(draw_button("normal"), "button_normal")
    save(draw_button("hover"), "button_hover")
    # фоны
    for lv in (1, 2, 3):
        save(draw_background(lv), f"bg_{lv}")
        save(draw_far_layer(lv), f"far_{lv}")
    make_sounds()
    print("Ресурсы сгенерированы:", len(list(IMG.glob('*.png'))), "изображений,",
          len(list(SND.glob('*.wav'))), "звуков")


if __name__ == "__main__":
    main()

"""Визуализация карт уровней и макета игрового экрана из данных игры.

Скрипт не требует arcade: использует только Pillow и те же PNG-ресурсы,
которые загружает игра. Применяется для иллюстраций пояснительной записки.

    python tools/render_level.py <выходной_каталог>
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# levels.py и settings.py не зависят от arcade, кроме констант клавиш:
# подставляем лёгкую заглушку, если библиотека не установлена.
try:
    import arcade  # noqa: F401
except ImportError:  # pragma: no cover
    sys.path.insert(0, str(ROOT / "tests"))
    import arcade_stub
    arcade_stub.install()

from game.levels import LEVELS, SOLID_CHARS  # noqa: E402

IMG = ROOT / "assets" / "images"
T = 48


def img(name: str) -> Image.Image:
    return Image.open(IMG / f"{name}.png").convert("RGBA")


def render_level(index: int) -> Image.Image:
    lv = LEVELS[index]
    w, h = lv.width * T, lv.height * T
    bg = img(f"bg_{lv.theme}")
    canvas = Image.new("RGBA", (w, h), bg.getpixel((0, 0)))
    for x in range(0, w, bg.width):
        canvas.alpha_composite(bg, (x, h - bg.height))
    far = img(f"far_{lv.theme}")
    for x in range(0, w, far.width):
        canvas.alpha_composite(far, (x, h - far.height))
    rows = lv.rows

    def put(name, col, r_from_top, bottom_aligned=True, dx=0):
        im = img(name)
        x = col * T + (T - im.width) // 2 + dx
        y = r_from_top * T + (T - im.height if bottom_aligned else (T - im.height) // 2)
        canvas.alpha_composite(im, (x, y))

    singles = {"c": "chip_0", "K": "key_0", "h": "health_0", "a": "ammo_0"}
    for i, line in enumerate(rows):
        for col, ch in enumerate(line):
            if ch == "#":
                above = rows[i - 1][col] if i else "."
                put("tile_fill" if above in SOLID_CHARS else "tile_top", col, i)
            elif ch == "=":
                put("tile_platform", col, i)
            elif ch == "G":
                put("gate", col, i)
    for i, line in enumerate(rows):
        for col, ch in enumerate(line):
            if ch == "^":
                put("spikes", col, i)
            elif ch in singles:
                put(singles[ch], col, i, bottom_aligned=False)
            elif ch == "F":
                put("checkpoint_off_0", col, i)
            elif ch == "X":
                put("exit_locked_0" if lv.exit_needs_boss else "exit_open_0", col, i)
            elif ch == "w":
                put("walker_walk_0_r", col, i)
            elif ch == "t":
                put("turret_idle_0_r", col, i)
            elif ch == "f":
                put("flyer_fly_0_r", col, i, bottom_aligned=False)
            elif ch == "B":
                put("boss_walk_0_l", col, i)
            elif ch == "S":
                put("player_idle_0_r", col, i)
    return canvas


def stacked(index: int, parts: int = 2, width: int = 1600) -> Image.Image:
    """Делит длинную карту на parts полос и укладывает их друг под другом."""
    full = render_level(index)
    seg = full.width // parts + 1
    strips = [full.crop((k * seg, 0, min((k + 1) * seg, full.width), full.height))
              for k in range(parts)]
    sheet = Image.new("RGB", (seg, full.height * parts + 6 * (parts - 1)), (255, 255, 255))
    for k, s in enumerate(strips):
        sheet.paste(s.convert("RGB"), (0, k * (full.height + 6)))
    ratio = width / sheet.width
    return sheet.resize((width, int(sheet.height * ratio)), Image.LANCZOS)


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)


def screen_mock(level_index: int = 0, cam_col: float = 0.0) -> Image.Image:
    """Макет игрового экрана 1000x640: фон, фрагмент мира и HUD."""
    full = render_level(level_index)
    x0 = int(cam_col * T)
    view = full.crop((x0, full.height - 640 if full.height > 640 else 0, x0 + 1000, full.height))
    scr = Image.new("RGBA", (1000, 640), (0, 0, 0, 255))
    scr.alpha_composite(view.resize((1000, int(view.height))) if view.height == 640 else view,
                        (0, 640 - view.height))
    d = ImageDraw.Draw(scr, "RGBA")
    d.rectangle((0, 0, 1000, 56), fill=(8, 12, 28, 215))
    for i in range(3):
        scr.alpha_composite(img("heart_full" if i < 3 else "heart_empty"), (14 + i * 36, 12))
    f = font(15)
    d.text((150, 20), "ЖИЗНИ ×3", font=f, fill=(235, 242, 255))
    d.text((262, 20), "ПАТРОНЫ 12", font=f, fill=(235, 242, 255))
    d.text((410, 20), "ЧИПЫ 0", font=f, fill=(235, 242, 255))
    d.text((520, 20), "ОЧКИ 0", font=font(15, True), fill=(255, 190, 70))
    d.text((690, 20), "ВРЕМЯ 00:05", font=f, fill=(235, 242, 255))
    d.text((800, 20), f"Ур. {level_index + 1}: {LEVELS[level_index].subtitle}", font=font(14),
           fill=(150, 165, 190))
    return scr.convert("RGB")


def menu_mock() -> Image.Image:
    scr = Image.new("RGBA", (1000, 640))
    scr.alpha_composite(img("bg_1"))
    scr.alpha_composite(img("far_1"))
    d = ImageDraw.Draw(scr, "RGBA")
    title = "NEON COURIER"
    f = font(54, True)
    tw = d.textlength(title, font=f)
    d.text(((1000 - tw) / 2, 160), title, font=f, fill=(0, 230, 200))
    sub = "Побег с орбитальной станции"
    f2 = font(20)
    d.text(((1000 - d.textlength(sub, font=f2)) / 2, 235), sub, font=f2, fill=(235, 242, 255))
    labels = ["ИГРАТЬ", "РЕКОРДЫ", "УПРАВЛЕНИЕ", "ВЫХОД"]
    for i, lab in enumerate(labels):
        b = img("button_hover" if i == 0 else "button_normal")
        y = 640 - (380 - i * 66) - 28
        scr.alpha_composite(b, (350, y))
        f3 = font(20, True)
        col = (235, 242, 255) if i == 0 else (150, 165, 190)
        d.text((500 - d.textlength(lab, font=f3) / 2, y + 14), lab, font=f3, fill=col)
    scr.alpha_composite(img("player_run_1_r"), (100, 640 - 90 - 54))
    scr.alpha_composite(img("walker_walk_0_l"), (840, 640 - 80 - 36))
    scr.alpha_composite(img("flyer_fly_0_l"), (790, 640 - 300 - 18))
    return scr.convert("RGB")


def sprite_sheet() -> Image.Image:
    """Таблица кадров анимации героя и врагов с подписями."""
    rows = [
        ("Герой: покой", [f"player_idle_{i}_r" for i in range(2)]),
        ("Герой: бег", [f"player_run_{i}_r" for i in range(4)]),
        ("Герой: прыжок / падение / урон", ["player_jump_0_r", "player_fall_0_r", "player_hurt_0_r"]),
        ("Дрон-ходок", [f"walker_walk_{i}_r" for i in range(4)]),
        ("Дрон-летун", [f"flyer_fly_{i}_r" for i in range(2)]),
        ("Турель / босс", ["turret_idle_0_r", "turret_fire_0_r", "boss_walk_0_r", "boss_hurt_0_r"]),
        ("Предметы", ["chip_0", "chip_1", "chip_2", "chip_3", "key_0", "health_0", "ammo_0",
                      "checkpoint_off_0", "checkpoint_on_0"]),
    ]
    W, rowh = 1100, 120
    sheet = Image.new("RGB", (W, rowh * len(rows)), (28, 36, 60))
    d = ImageDraw.Draw(sheet)
    f = font(16)
    for r, (label, names) in enumerate(rows):
        d.text((14, r * rowh + 50), label, font=f, fill=(235, 242, 255))
        x = 330
        for n in names:
            im = img(n)
            s = 1.0
            if im.height > 100:
                s = 100 / im.height
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
            sheet.paste(im, (x, r * rowh + (rowh - im.height) // 2), im)
            x += im.width + 24
    return sheet


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        stacked(i, parts=2).save(out / f"level{i + 1}.png")
    screen_mock(0, 0).save(out / "screen_l1.png")
    screen_mock(1, 41).save(out / "screen_l2.png")
    screen_mock(2, 88).save(out / "screen_l3.png")
    menu_mock().save(out / "menu.png")
    sprite_sheet().save(out / "sprites.png")
    print("готово:", sorted(p.name for p in out.iterdir()))

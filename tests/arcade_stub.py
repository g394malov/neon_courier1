"""Минимальная заглушка библиотеки arcade для запуска логики игры без окна.

Нужна только для автоматических тестов в среде без OpenGL/установленного
arcade. Эмулирует спрайты, списки спрайтов, коллизии AABB, физику
платформера (гравитация + разрешение столкновений), камеру и экраны.
При наличии настоящей библиотеки (pip install arcade) тесты используют её
только для проверки импортов, а игровую логику прогоняют на заглушке.
"""
from __future__ import annotations

import sys
import types

from PIL import Image


# ---------------------------------------------------------------- клавиши
class _Keys:
    LEFT, RIGHT, UP, DOWN = 65361, 65363, 65362, 65364
    SPACE, ESCAPE, ENTER, RETURN, BACKSPACE = 32, 65307, 65293, 65293, 65288
    KEY_0 = 48
    KEY_9 = 57
    A, Z = 97, 122


for _c in "abcdefghijklmnopqrstuvwxyz":
    setattr(_Keys, _c.upper(), ord(_c))
for _d in range(10):
    setattr(_Keys, f"KEY_{_d}", 48 + _d)
_Keys.LEFT, _Keys.RIGHT = 65361, 65363


# ---------------------------------------------------------------- текстуры
class Texture:
    def __init__(self, path: str):
        self.path = path
        with Image.open(path) as im:
            self.width, self.height = im.size


def load_texture(path):
    return Texture(str(path))


# ---------------------------------------------------------------- спрайты
class Sprite:
    def __init__(self, path_or_texture=None, scale=1.0, center_x=0.0, center_y=0.0, **kw):
        self._tex = path_or_texture
        self.center_x = float(center_x)
        self.center_y = float(center_y)
        self.change_x = 0.0
        self.change_y = 0.0
        self.alpha = 255
        self.color = (255, 255, 255, 255)
        self.sprite_lists: list = []

    @property
    def texture(self):
        return self._tex

    @texture.setter
    def texture(self, t):
        self._tex = t

    @property
    def width(self):
        return self._tex.width

    @property
    def height(self):
        return self._tex.height

    left = property(lambda s: s.center_x - s.width / 2,
                    lambda s, v: setattr(s, "center_x", v + s.width / 2))
    right = property(lambda s: s.center_x + s.width / 2,
                     lambda s, v: setattr(s, "center_x", v - s.width / 2))
    bottom = property(lambda s: s.center_y - s.height / 2,
                      lambda s, v: setattr(s, "center_y", v + s.height / 2))
    top = property(lambda s: s.center_y + s.height / 2,
                   lambda s, v: setattr(s, "center_y", v - s.height / 2))

    def remove_from_sprite_lists(self):
        for lst in list(self.sprite_lists):
            lst.remove(self)


class SpriteList(list):
    def __init__(self, use_spatial_hash=False):
        super().__init__()

    def append(self, s):
        super().append(s)
        s.sprite_lists.append(self)

    def remove(self, s):
        super().remove(s)
        if self in s.sprite_lists:
            s.sprite_lists.remove(self)

    def clear(self):
        for s in list(self):
            self.remove(s)

    def draw(self, *a, **k):
        pass


def check_for_collision(a, b) -> bool:
    return (a.left < b.right and a.right > b.left and
            a.bottom < b.top and a.top > b.bottom)


def check_for_collision_with_list(s, lst):
    return [o for o in list(lst) if o is not s and check_for_collision(s, o)]


# ---------------------------------------------------------------- физика
class PhysicsEnginePlatformer:
    def __init__(self, player_sprite, platforms=None, gravity_constant=0.5,
                 ladders=None, walls=None):
        self.p = player_sprite
        self.walls = walls if walls is not None else SpriteList()
        self.g = gravity_constant

    def can_jump(self, y_distance=5):
        self.p.center_y -= y_distance
        hit = check_for_collision_with_list(self.p, self.walls)
        self.p.center_y += y_distance
        return bool(hit)

    def update(self):
        p = self.p
        p.change_y -= self.g
        p.center_x += p.change_x
        for w in check_for_collision_with_list(p, self.walls):
            if p.change_x > 0:
                p.right = min(p.right, w.left)
            elif p.change_x < 0:
                p.left = max(p.left, w.right)
        p.center_y += p.change_y
        for w in check_for_collision_with_list(p, self.walls):
            if p.change_y > 0:
                p.top = min(p.top, w.bottom)
            elif p.change_y < 0:
                p.bottom = max(p.bottom, w.top)
            p.change_y = 0


# ------------------------------------------------------------ камера/текст
class Camera2D:
    def __init__(self, *a, **k):
        self.position = (500.0, 320.0)

    def use(self):
        pass


class Text:
    def __init__(self, text, x, y, color=None, font_size=12, **kw):
        self.text, self.x, self.y, self.color = text, x, y, color

    def draw(self):
        pass


def _noop(*a, **k):
    pass


# ---------------------------------------------------------------- окна
class View:
    window = None

    def __init__(self):
        self.window = Window._current

    def clear(self):
        pass

    def on_show_view(self):
        pass

    def on_update(self, dt):
        pass

    def on_draw(self):
        pass


class Window:
    _current = None

    def __init__(self, width=800, height=600, title="", **kw):
        self.width, self.height = width, height
        Window._current = self
        self.current_view = None

    def show_view(self, view):
        view.window = self
        self.current_view = view
        view.on_show_view()


def install() -> types.ModuleType:
    """Регистрирует заглушку как модуль ``arcade``."""
    m = types.ModuleType("arcade")
    m.key = _Keys
    m.Texture, m.load_texture = Texture, load_texture
    m.Sprite, m.SpriteList = Sprite, SpriteList
    m.check_for_collision = check_for_collision
    m.check_for_collision_with_list = check_for_collision_with_list
    m.PhysicsEnginePlatformer = PhysicsEnginePlatformer
    m.Camera2D, m.Text = Camera2D, Text
    m.View, m.Window = View, Window
    for name in ("draw_lrbt_rectangle_filled", "draw_lrbt_rectangle_outline",
                 "draw_circle_filled", "load_sound", "play_sound", "run", "exit"):
        setattr(m, name, _noop)
    sys.modules["arcade"] = m
    return m

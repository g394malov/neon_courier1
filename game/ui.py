"""Элементы интерфейса: подписи, кнопки с эффектом наведения, фон."""
from __future__ import annotations

from typing import Callable

import arcade

from . import settings as S
from .assets import Assets


def fill_rect(left: float, right: float, bottom: float, top: float, color) -> None:
    """Закрашенный прямоугольник (единая точка вызова API Arcade)."""
    arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, color)


def outline_rect(left: float, right: float, bottom: float, top: float, color, width=2) -> None:
    arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, color, width)


class Label:
    """Обёртка над arcade.Text: пересоздаёт текст только при изменении."""

    def __init__(self, text: str, x: float, y: float, size: int = 18,
                 color=S.C_TEXT, anchor_x: str = "left", anchor_y: str = "baseline",
                 bold: bool = False):
        self._text = text
        self.obj = arcade.Text(text, x, y, color=color, font_size=size,
                               font_name=S.FONT, anchor_x=anchor_x, anchor_y=anchor_y,
                               bold=bold)

    def set(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self.obj.text = text

    def set_color(self, color) -> None:
        self.obj.color = color

    def move(self, x: float, y: float) -> None:
        self.obj.x, self.obj.y = x, y

    def draw(self) -> None:
        self.obj.draw()


class Button:
    """Кнопка: меняет картинку при наведении мыши или выборе с клавиатуры."""

    def __init__(self, text: str, cx: float, cy: float, callback: Callable[[], None]):
        self.sprite = arcade.Sprite(Assets.tex("button_normal"), center_x=cx, center_y=cy)
        self._sprites = arcade.SpriteList()
        self._sprites.append(self.sprite)
        self.label = Label(text, cx, cy, 20, S.C_TEXT, "center", "center", bold=True)
        self.callback = callback
        self.hover = False

    def set_hover(self, value: bool) -> None:
        if value != self.hover:
            self.hover = value
            self.sprite.texture = Assets.tex("button_hover" if value else "button_normal")
            self.label.set_color(S.C_TEXT if value else S.C_DIM)

    def contains(self, x: float, y: float) -> bool:
        return (abs(x - self.sprite.center_x) <= self.sprite.width / 2
                and abs(y - self.sprite.center_y) <= self.sprite.height / 2)

    def draw(self) -> None:
        self._sprites.draw()
        self.label.draw()


class ButtonMenu:
    """Вертикальное меню из кнопок: мышь + клавиатура (↑ ↓ Enter)."""

    def __init__(self, items: list[tuple[str, Callable[[], None]]],
                 cx: float = S.SCREEN_W / 2, top: float = 330, gap: float = 70):
        self.buttons = [Button(text, cx, top - i * gap, cb) for i, (text, cb) in enumerate(items)]
        self.index = 0
        self._refresh()

    def _refresh(self) -> None:
        for i, b in enumerate(self.buttons):
            b.set_hover(i == self.index)

    def on_mouse_motion(self, x: float, y: float) -> None:
        for i, b in enumerate(self.buttons):
            if b.contains(x, y):
                self.index = i
        self._refresh()

    def on_mouse_press(self, x: float, y: float) -> None:
        for b in self.buttons:
            if b.contains(x, y):
                b.callback()
                return

    def on_key_press(self, key: int) -> None:
        if key in (arcade.key.UP, arcade.key.W):
            self.index = (self.index - 1) % len(self.buttons)
        elif key in (arcade.key.DOWN, arcade.key.S):
            self.index = (self.index + 1) % len(self.buttons)
        elif key in (arcade.key.ENTER, arcade.key.RETURN, arcade.key.SPACE):
            self.buttons[self.index].callback()
        self._refresh()

    def draw(self) -> None:
        for b in self.buttons:
            b.draw()


class Backdrop:
    """Фон: градиент + параллакс-слой силуэтов (две бесшовные копии)."""

    def __init__(self, theme: int = 1):
        self.bg = arcade.SpriteList()
        self.bg.append(arcade.Sprite(Assets.tex(f"bg_{theme}"),
                                     center_x=S.SCREEN_W / 2, center_y=S.SCREEN_H / 2))
        self.far = arcade.SpriteList()
        for i in range(2):
            self.far.append(arcade.Sprite(Assets.tex(f"far_{theme}"),
                                          center_x=S.SCREEN_W * (i + 0.5),
                                          center_y=S.SCREEN_H / 2))

    def draw(self, scroll: float = 0.0) -> None:
        offset = (scroll * 0.25) % S.SCREEN_W
        for i, spr in enumerate(self.far):
            spr.center_x = S.SCREEN_W * (i + 0.5) - offset
        self.bg.draw()
        self.far.draw()

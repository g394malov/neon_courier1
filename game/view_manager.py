"""Менеджер экранов со стеком (паузa поверх игры и возврат назад)."""
from __future__ import annotations

import arcade


class ViewManager:
    """Хранит стек экранов. push — открыть поверх, pop — вернуться,
    goto — полностью заменить текущую цепочку новым экраном."""

    def __init__(self, window: arcade.Window):
        self.window = window
        self.stack: list[arcade.View] = []

    @property
    def current(self) -> arcade.View | None:
        return self.stack[-1] if self.stack else None

    def goto(self, view: arcade.View) -> None:
        self.stack.clear()
        self.stack.append(view)
        self.window.show_view(view)

    def push(self, view: arcade.View) -> None:
        self.stack.append(view)
        self.window.show_view(view)

    def pop(self) -> None:
        if len(self.stack) > 1:
            self.stack.pop()
            self.window.show_view(self.stack[-1])

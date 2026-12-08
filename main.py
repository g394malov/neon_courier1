"""Точка входа игры «Neon Courier».

Запуск:
    pip install -r requirements.txt
    python main.py
"""
import arcade

from game import settings as S
from game.leaderboard import Leaderboard
from game.screens import MenuView
from game.view_manager import ViewManager


def main() -> None:
    window = arcade.Window(S.SCREEN_W, S.SCREEN_H, S.TITLE, update_rate=1 / 60)
    window.views = ViewManager(window)        # стек экранов
    window.leaderboard = Leaderboard()        # таблица рекордов (файл data/records.json)
    window.views.goto(MenuView())
    arcade.run()


if __name__ == "__main__":
    main()

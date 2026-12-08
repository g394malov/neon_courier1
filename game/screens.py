"""Экраны меню: главное меню, управление, рекорды, пауза, итог партии."""
from __future__ import annotations

import arcade

from . import settings as S
from .entities import Flyer, Player, Walker
from .leaderboard import MAX_NAME_LEN, ScoreEntry
from .session import GameSession
from .ui import Backdrop, ButtonMenu, Label, fill_rect, outline_rect

CX = S.SCREEN_W / 2


class BaseScreen(arcade.View):
    """Общая основа экранов: фон с параллаксом, экранная камера."""

    theme = 1

    def __init__(self):
        super().__init__()
        self.backdrop = Backdrop(self.theme)
        self.cam = arcade.Camera2D()
        self.scroll = 0.0

    def on_update(self, dt: float) -> None:
        self.scroll += dt * 40

    def begin_draw(self) -> None:
        self.clear()
        self.cam.use()
        self.backdrop.draw(self.scroll)


# ===========================================================================
class MenuView(BaseScreen):
    """Главное меню с анимированными персонажами."""

    def __init__(self):
        super().__init__()
        self.title = Label("NEON COURIER", CX, 520, 54, S.C_ACCENT, "center", "center", True)
        self.sub = Label("Побег с орбитальной станции", CX, 466, 20, S.C_TEXT, "center", "center")
        self.menu = ButtonMenu([
            ("ИГРАТЬ", self.start_game),
            ("РЕКОРДЫ", self.show_records),
            ("УПРАВЛЕНИЕ", self.show_help),
            ("ВЫХОД", arcade.exit),
        ], top=380, gap=66)
        # демонстрационные анимированные спрайты
        self.demo = arcade.SpriteList()
        self.hero = Player(120, 90)
        self.hero.set_state("run_r")
        self.bot = Walker(S.SCREEN_W - 120, 80)
        self.fly = Flyer(S.SCREEN_W - 200, 300)
        self.fly.home = (self.fly.center_x, self.fly.center_y)
        for s in (self.hero, self.bot, self.fly):
            self.demo.append(s)
        self.footer = Label("Курсор мыши или ↑ ↓ + ENTER", CX, 28, 14, S.C_DIM, "center", "center")
        self._t = 0.0

    def start_game(self) -> None:
        from .game_view import GameView
        self.window.views.goto(GameView(GameSession()))

    def show_records(self) -> None:
        self.window.views.push(LeaderboardView())

    def show_help(self) -> None:
        self.window.views.push(HelpView())

    def on_update(self, dt: float) -> None:
        super().on_update(dt)
        self._t += dt
        self.hero.set_state("run_r")
        self.hero.animate(dt)
        self.bot.set_state("walk_l")
        self.bot.animate(dt)
        self.fly.set_state("fly_l")
        self.fly.animate(dt)
        import math
        self.fly.center_y = 300 + math.sin(self._t * 2) * 14

    def on_draw(self) -> None:
        self.begin_draw()
        self.demo.draw()
        self.title.draw()
        self.sub.draw()
        self.menu.draw()
        self.footer.draw()

    def on_mouse_motion(self, x, y, dx, dy) -> None:
        self.menu.on_mouse_motion(x, y)

    def on_mouse_press(self, x, y, button, modifiers) -> None:
        self.menu.on_mouse_press(x, y)

    def on_key_press(self, key, modifiers) -> None:
        self.menu.on_key_press(key)


# ===========================================================================
class HelpView(BaseScreen):
    """Описание управления и правил."""

    def __init__(self):
        super().__init__()
        self.title = Label("УПРАВЛЕНИЕ", CX, 560, 36, S.C_ACCENT, "center", "center", True)
        self.rows: list[tuple[Label, Label]] = []
        y = 490
        for action, keys in S.ACTION_HINTS:
            self.rows.append((Label(action, 230, y, 19, S.C_TEXT, anchor_y="center"),
                              Label(keys, 560, y, 19, S.C_WARN, anchor_y="center", bold=True)))
            y -= 46
        rules = [
            "Собирайте чипы данных и аптечки, стреляйте по дронам.",
            "Найдите ключ-карту, чтобы открыть ворота. Ямы и шипы опасны.",
            "На последнем уровне победите Стража, чтобы открыть портал.",
        ]
        self.rules = [Label(t, CX, 230 - i * 34, 16, S.C_DIM, "center", "center")
                      for i, t in enumerate(rules)]
        self.back = Label("ESC / ENTER — назад", CX, 40, 15, S.C_DIM, "center", "center")

    def on_draw(self) -> None:
        self.begin_draw()
        fill_rect(150, S.SCREEN_W - 150, 70, 600, S.C_PANEL)
        self.title.draw()
        for a, b in self.rows:
            a.draw()
            b.draw()
        for r in self.rules:
            r.draw()
        self.back.draw()

    def on_key_press(self, key, modifiers) -> None:
        if key in (arcade.key.ESCAPE, arcade.key.ENTER, arcade.key.BACKSPACE):
            self.window.views.pop()

    def on_mouse_press(self, x, y, button, modifiers) -> None:
        self.window.views.pop()


# ===========================================================================
class LeaderboardView(BaseScreen):
    """Таблица рекордов (10 лучших результатов из файла)."""

    COLS = (150, 230, 450, 560, 700, 830)   # x-координаты колонок

    def __init__(self, highlight: ScoreEntry | None = None):
        super().__init__()
        self.title = Label("ТАБЛИЦА РЕКОРДОВ", CX, 580, 34, S.C_ACCENT, "center", "center", True)
        board = self.window.leaderboard
        board.load()
        headers = ("№", "ИГРОК", "ОЧКИ", "УРОВЕНЬ", "ВРЕМЯ", "ДАТА")
        self.header = [Label(h, x, 530, 14, S.C_DIM, anchor_y="center", bold=True)
                       for h, x in zip(headers, self.COLS)]
        self.rows: list[list[Label]] = []
        top = board.top(10)
        for i, e in enumerate(top):
            y = 490 - i * 40
            color = S.C_WARN if (highlight is not None and e == highlight) else S.C_TEXT
            result = "победа" if e.won else f"ур. {e.level}"
            vals = (str(i + 1), e.name, str(e.score), result,
                    f"{e.seconds // 60:02d}:{e.seconds % 60:02d}", e.date)
            self.rows.append([Label(v, x, y, 17, color, anchor_y="center")
                              for v, x in zip(vals, self.COLS)])
        self.empty = Label("Пока нет результатов. Сыграйте первую партию!", CX, 330, 18,
                           S.C_DIM, "center", "center")
        self.n_rows = len(top)
        self.back = Label("ESC / ENTER — назад", CX, 30, 15, S.C_DIM, "center", "center")

    def on_draw(self) -> None:
        self.begin_draw()
        fill_rect(110, S.SCREEN_W - 110, 60, 610, S.C_PANEL)
        self.title.draw()
        for h in self.header:
            h.draw()
        for row in self.rows:
            for cell in row:
                cell.draw()
        if not self.n_rows:
            self.empty.draw()
        self.back.draw()

    def _close(self) -> None:
        views = self.window.views
        if len(views.stack) > 1:
            views.pop()
        else:
            views.goto(MenuView())

    def on_key_press(self, key, modifiers) -> None:
        if key in (arcade.key.ESCAPE, arcade.key.ENTER, arcade.key.BACKSPACE):
            self._close()

    def on_mouse_press(self, x, y, button, modifiers) -> None:
        self._close()


# ===========================================================================
class PauseView(arcade.View):
    """Пауза поверх игры (экран кладётся в стек и снимается со стека)."""

    def __init__(self, game_view: arcade.View):
        super().__init__()
        self.game_view = game_view
        self.cam = arcade.Camera2D()
        self.title = Label("ПАУЗА", CX, 470, 44, S.C_ACCENT, "center", "center", True)
        self.menu = ButtonMenu([
            ("ПРОДОЛЖИТЬ", self.resume),
            ("В ГЛАВНОЕ МЕНЮ", self.to_menu),
        ], top=370, gap=70)

    def resume(self) -> None:
        self.window.views.pop()

    def to_menu(self) -> None:
        self.window.views.goto(MenuView())

    def on_draw(self) -> None:
        self.game_view.on_draw()          # «замороженная» игра на заднем плане
        self.cam.use()
        fill_rect(0, S.SCREEN_W, 0, S.SCREEN_H, (0, 0, 10, 170))
        self.title.draw()
        self.menu.draw()

    def on_mouse_motion(self, x, y, dx, dy) -> None:
        self.menu.on_mouse_motion(x, y)

    def on_mouse_press(self, x, y, button, modifiers) -> None:
        self.menu.on_mouse_press(x, y)

    def on_key_press(self, key, modifiers) -> None:
        if S.KEY_TO_ACTION.get(key) == "pause":
            self.resume()
        else:
            self.menu.on_key_press(key)


# ===========================================================================
class ResultView(BaseScreen):
    """Итог партии (победа или поражение) с вводом имени для таблицы рекордов."""

    def __init__(self, session: GameSession, won: bool, seconds: float):
        self.won = won
        self.theme = 1 if won else 3
        super().__init__()
        self.session = session
        self.seconds = int(seconds)
        self.name = ""
        self.saved = False
        board = self.window.leaderboard
        self.in_top = board.qualifies(session.score)

        head = "ПОБЕДА!" if won else "ИГРА ОКОНЧЕНА"
        self.title = Label(head, CX, 540, 52, S.C_ACCENT if won else S.C_BAD,
                           "center", "center", True)
        t = self.seconds
        lines = [
            f"Очки: {session.score}",
            f"Собрано чипов: {session.chips}",
            f"Уничтожено врагов: {session.kills}",
            f"Достигнут уровень: {session.level_number}",
            f"Время: {t // 60:02d}:{t % 60:02d}",
        ]
        self.lines = [Label(s, CX, 460 - i * 36, 20, S.C_WARN if i == 0 else S.C_TEXT,
                            "center", "center", i == 0) for i, s in enumerate(lines)]
        prompt = ("Новый рекорд! Введите имя (латиница/цифры):" if self.in_top
                  else "Введите имя для таблицы (латиница/цифры):")
        self.prompt = Label(prompt, CX, 250, 17, S.C_TEXT, "center", "center")
        self.name_label = Label("_", CX, 205, 30, S.C_ACCENT, "center", "center", True)
        self.hint = Label("ENTER — сохранить результат   ·   ESC — в меню без сохранения",
                          CX, 60, 14, S.C_DIM, "center", "center")
        self._t = 0.0

    def on_update(self, dt: float) -> None:
        super().on_update(dt)
        self._t += dt
        cursor = "_" if int(self._t * 2) % 2 == 0 else " "
        self.name_label.set(self.name + cursor)

    def on_draw(self) -> None:
        self.begin_draw()
        fill_rect(210, S.SCREEN_W - 210, 90, 590, S.C_PANEL)
        outline_rect(210, S.SCREEN_W - 210, 90, 590, S.C_ACCENT if self.won else S.C_BAD, 3)
        self.title.draw()
        for ln in self.lines:
            ln.draw()
        self.prompt.draw()
        self.name_label.draw()
        self.hint.draw()

    def on_key_press(self, key, modifiers) -> None:
        if key == arcade.key.ESCAPE:
            self.window.views.goto(MenuView())
        elif key in (arcade.key.ENTER, arcade.key.RETURN):
            self._save()
        elif key == arcade.key.BACKSPACE:
            self.name = self.name[:-1]
        elif len(self.name) < MAX_NAME_LEN:
            ch = self._key_to_char(key)
            if ch:
                self.name += ch

    @staticmethod
    def _key_to_char(key: int) -> str:
        if arcade.key.A <= key <= arcade.key.Z:
            return chr(key).upper()
        if arcade.key.KEY_0 <= key <= arcade.key.KEY_9:
            return chr(key)
        return ""

    def _save(self) -> None:
        if self.saved:
            return
        self.saved = True
        entry = self.window.leaderboard.add(
            self.name or "PLAYER", self.session.score, self.session.level_number,
            self.won, self.seconds)
        self.window.views.goto(LeaderboardView(highlight=entry))

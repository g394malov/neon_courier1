"""Игровой мир: построение уровня из карты и хранение его объектов."""
from __future__ import annotations

import arcade

from . import settings as S
from .assets import Assets
from .entities import (Boss, Checkpoint, Exit, Flyer, Pickup, Turret, Walker,
                       Enemy)
from .levels import SOLID_CHARS, LevelData
from .settings import TILE


class Level:
    """Runtime-представление уровня.

    Из карты (список строк) создаются списки спрайтов. Для быстрых проверок
    «есть ли препятствие в точке» (ИИ врагов, снаряды) используется
    множество ``solid`` с координатами занятых клеток.
    """

    def __init__(self, data: LevelData):
        self.data = data
        self.width_px = data.width * TILE
        self.height_px = S.WORLD_H

        self.walls = arcade.SpriteList(use_spatial_hash=True)
        self.hazards = arcade.SpriteList(use_spatial_hash=True)
        self.pickups = arcade.SpriteList()
        self.enemies = arcade.SpriteList()
        self.checkpoints = arcade.SpriteList()
        self.exit_list = arcade.SpriteList()
        self.gates: list[arcade.Sprite] = []

        self.solid: set[tuple[int, int]] = set()      # множество клеток-препятствий
        self.start: tuple[float, float] = (TILE * 2, TILE * 2)  # (x, bottom)
        self.exit: Exit | None = None
        self.boss: Boss | None = None

        # словарь «символ карты -> метод-фабрика»
        self._factories = {
            "#": self._make_ground, "=": self._make_platform, "^": self._make_spikes,
            "G": self._make_gate, "c": self._make_pickup, "K": self._make_pickup,
            "h": self._make_pickup, "a": self._make_pickup, "S": self._make_start,
            "X": self._make_exit, "w": self._make_enemy, "f": self._make_enemy,
            "t": self._make_enemy, "B": self._make_enemy, "F": self._make_checkpoint,
        }
        self._build()

    # ---------------------------------------------------------------- сборка
    def _build(self) -> None:
        rows = self.data.rows
        height = len(rows)
        for i, line in enumerate(rows):
            r = height - 1 - i                      # номер строки снизу
            for col, ch in enumerate(line):
                factory = self._factories.get(ch)
                if factory:
                    factory(ch, col, r, i)

    @staticmethod
    def _center(col: int, r: int) -> tuple[float, float]:
        return (col + 0.5) * TILE, (r + 0.5) * TILE

    def _add_wall(self, tex: str, col: int, r: int) -> arcade.Sprite:
        cx, cy = self._center(col, r)
        spr = arcade.Sprite(Assets.tex(tex), center_x=cx, center_y=cy)
        self.walls.append(spr)
        self.solid.add((col, r))
        return spr

    def _make_ground(self, ch, col, r, row_idx):
        above = self.data.rows[row_idx - 1][col] if row_idx > 0 else "."
        self._add_wall("tile_fill" if above in SOLID_CHARS else "tile_top", col, r)

    def _make_platform(self, ch, col, r, row_idx):
        self._add_wall("tile_platform", col, r)

    def _make_gate(self, ch, col, r, row_idx):
        self.gates.append(self._add_wall("gate", col, r))

    def _make_spikes(self, ch, col, r, row_idx):
        spr = arcade.Sprite(Assets.tex("spikes"), center_x=(col + 0.5) * TILE,
                            center_y=r * TILE + 12)
        self.hazards.append(spr)

    def _make_pickup(self, ch, col, r, row_idx):
        kind = {"c": "chip", "K": "key", "h": "health", "a": "ammo"}[ch]
        cx, cy = self._center(col, r)
        self.pickups.append(Pickup(kind, cx, cy))

    def _make_start(self, ch, col, r, row_idx):
        self.start = ((col + 0.5) * TILE, r * TILE + 1)

    def _make_checkpoint(self, ch, col, r, row_idx):
        cp = Checkpoint((col + 0.5) * TILE, 0)
        cp.bottom = r * TILE
        self.checkpoints.append(cp)

    def _make_exit(self, ch, col, r, row_idx):
        ex = Exit((col + 0.5) * TILE, 0, locked=self.data.exit_needs_boss)
        ex.bottom = r * TILE
        self.exit = ex
        self.exit_list.append(ex)

    def _make_enemy(self, ch, col, r, row_idx):
        enemy_cls = {"w": Walker, "f": Flyer, "t": Turret, "B": Boss}[ch]
        cx = (col + 0.5) * TILE
        enemy: Enemy = enemy_cls(cx, 0)
        if ch == "f":
            enemy.center_y = (r + 0.5) * TILE
            enemy.home = (enemy.center_x, enemy.center_y)
        else:
            enemy.bottom = r * TILE
        if ch == "B":
            lo, hi = self.data.boss_range
            enemy.min_x, enemy.max_x = lo * TILE, (hi + 1) * TILE
            self.boss = enemy  # type: ignore[assignment]
        self.enemies.append(enemy)

    # ---------------------------------------------------------------- запросы
    def is_solid(self, x: float, y: float) -> bool:
        """Есть ли твёрдый тайл в точке мира (x, y)."""
        return (int(x // TILE), int(y // TILE)) in self.solid

    def open_gates(self) -> int:
        """Убирает ворота из мира. Возвращает количество удалённых секций."""
        count = len(self.gates)
        for g in self.gates:
            self.solid.discard((int(g.center_x // TILE), int(g.center_y // TILE)))
            g.remove_from_sprite_lists()
        self.gates.clear()
        return count

    def gate_near(self, x: float, y: float, dist: float = 80.0) -> bool:
        return any(abs(g.center_x - x) < dist and abs(g.center_y - y) < 200 for g in self.gates)

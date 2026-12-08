"""Состояние одного прохождения игры (между уровнями)."""
from __future__ import annotations

from dataclasses import dataclass

from . import settings as S


@dataclass
class GameSession:
    """Изменяемые данные текущей партии: очки, жизни, прогресс по уровням."""
    score: int = 0
    lives: int = S.PLAYER_LIVES
    level_index: int = 0
    chips: int = 0
    kills: int = 0
    total_time: float = 0.0     # суммарное время на завершённых уровнях, с

    @property
    def level_number(self) -> int:
        return self.level_index + 1

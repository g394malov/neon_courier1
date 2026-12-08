"""Описание уровней.

Каждый уровень хранится как список строк-«карта» (сверху вниз). Один символ —
один тайл 48x48 px. Карты собираются программно из примитивов класса
:class:`LevelCanvas`, чтобы легко править и проверять достижимость прыжков.

Условные обозначения (легенда):

    #  твёрдый блок земли        =  металлическая платформа
    ^  шипы                      c  чип данных (монета)
    K  ключ                      G  ворота (открываются ключом)
    S  старт игрока              X  выход (портал)
    w  дрон-ходок                f  дрон-летун
    t  турель                    B  босс «Страж»
    h  аптечка                   a  боеприпасы
    F  контрольная точка         .  пустота
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .settings import LEVEL_ROWS

LEGEND = {
    "#": "ground", "=": "platform", "^": "spikes", "c": "chip", "K": "key",
    "G": "gate", "S": "start", "X": "exit", "w": "walker", "f": "flyer",
    "t": "turret", "B": "boss", "h": "health", "a": "ammo", "F": "checkpoint",
    ".": "empty",
}
SOLID_CHARS = frozenset("#=G")


@dataclass(frozen=True)
class LevelData:
    """Неизменяемое описание уровня."""
    name: str
    subtitle: str
    rows: tuple[str, ...]          # сверху вниз
    par_time: int                  # «эталонное» время прохождения, с
    theme: int                     # номер фона 1..3
    exit_needs_boss: bool = False
    boss_range: tuple[int, int] = field(default=(0, 0))  # колонки патруля босса

    @property
    def width(self) -> int:
        return len(self.rows[0])

    @property
    def height(self) -> int:
        return len(self.rows)


class LevelCanvas:
    """Холст для сборки карты. Строка 0 — самая нижняя."""

    def __init__(self, width: int, height: int = LEVEL_ROWS):
        self.w, self.h = width, height
        self.cells = [["."] * width for _ in range(height)]

    def put(self, ch: str, x: int, row: int, overwrite: bool = False) -> None:
        if not (0 <= x < self.w and 0 <= row < self.h):
            raise IndexError(f"Клетка ({x},{row}) вне карты {self.w}x{self.h}")
        if self.cells[row][x] != "." and not overwrite:
            raise ValueError(f"Клетка ({x},{row}) занята: {self.cells[row][x]!r}, хотели {ch!r}")
        self.cells[row][x] = ch

    def fill(self, x0: int, x1: int, r0: int, r1: int, ch: str) -> None:
        for x in range(x0, x1 + 1):
            for r in range(r0, r1 + 1):
                self.put(ch, x, r)

    def ground(self, pits: list[tuple[int, int]] | None = None) -> None:
        """Земля толщиной 2 тайла по всей ширине, кроме ям (включительно)."""
        pits = pits or []
        for x in range(self.w):
            if any(a <= x <= b for a, b in pits):
                continue
            self.fill(x, x, 0, 1, "#")

    def platform(self, x0: int, x1: int, row: int) -> None:
        self.fill(x0, x1, row, row, "=")

    def arc(self, x0: int, x1: int, row: int, ch: str = "c") -> None:
        """Дуга из предметов над ямой: края на row, центр на row+1."""
        xs = list(range(x0, x1 + 1))
        for i, x in enumerate(xs):
            self.put(ch, x, row + (1 if 0 < i < len(xs) - 1 else 0))

    def to_rows(self) -> tuple[str, ...]:
        return tuple("".join(r) for r in reversed(self.cells))


# --------------------------------------------------------------------------
def _level_1() -> LevelData:
    c = LevelCanvas(80)
    c.ground(pits=[(22, 24), (46, 48), (69, 71)])
    c.put("S", 2, 2)
    c.fill(6, 8, 2, 2, "c")
    c.platform(10, 13, 4)
    c.fill(11, 12, 5, 5, "c")
    c.put("w", 17, 2)
    c.arc(22, 24, 4)
    c.platform(27, 29, 4)
    c.platform(32, 34, 6)
    c.put("c", 28, 5)
    c.put("c", 33, 7)
    c.put("a", 36, 2)
    c.put("F", 38, 2)
    c.put("w", 42, 2)
    c.arc(46, 48, 4)
    c.put("a", 52, 2)
    c.fill(55, 56, 2, 2, "^")
    c.put("h", 59, 2)
    c.put("f", 62, 6)
    c.platform(62, 64, 4)
    c.fill(62, 64, 5, 5, "c")
    c.arc(69, 71, 4)
    c.put("w", 75, 2)
    c.put("X", 77, 2)
    return LevelData("Уровень 1", "Грузовой док", c.to_rows(), par_time=90, theme=1)


def _level_2() -> LevelData:
    c = LevelCanvas(100)
    c.ground(pits=[(20, 22), (34, 36), (58, 60), (80, 82)])
    c.put("S", 2, 2)
    c.fill(5, 7, 2, 2, "c")
    c.put("w", 9, 2)
    c.platform(12, 15, 4)
    c.put("t", 14, 5)
    c.arc(20, 22, 4)
    c.platform(25, 27, 4)
    c.platform(29, 31, 6)
    c.put("a", 28, 2)
    c.fill(30, 31, 2, 2, "^")
    c.put("c", 26, 5)
    c.put("c", 30, 7)
    c.arc(34, 36, 4)
    c.put("F", 38, 2)
    c.platform(39, 41, 4)
    c.put("t", 40, 5)
    c.put("w", 43, 2)
    c.put("f", 45, 8)
    c.platform(44, 46, 4)
    c.platform(48, 50, 6)
    c.platform(52, 54, 8)
    c.put("c", 45, 5)
    c.put("c", 49, 7)
    c.put("K", 53, 9)
    c.put("F", 47, 2)
    c.fill(52, 53, 2, 2, "^")
    c.put("h", 56, 2)
    c.arc(58, 60, 4)
    c.put("w", 63, 2)
    c.fill(67, 67, 2, 6, "G")
    c.fill(69, 71, 2, 2, "c")
    c.put("a", 73, 2)
    c.put("w", 75, 2)
    c.put("f", 77, 6)
    c.arc(80, 82, 4)
    c.put("F", 84, 2)
    c.put("w", 86, 2)
    c.put("t", 88, 2)
    c.put("f", 90, 6)
    c.fill(91, 92, 2, 2, "^")
    c.platform(93, 95, 4)
    c.fill(94, 94, 5, 5, "c")
    c.put("X", 97, 2)
    return LevelData("Уровень 2", "Фабрика дронов", c.to_rows(), par_time=130, theme=2)


def _level_3() -> LevelData:
    c = LevelCanvas(112)
    c.ground(pits=[(18, 20), (32, 34), (46, 48), (62, 64), (76, 78)])
    c.put("S", 2, 2)
    c.fill(5, 6, 2, 2, "c")
    c.put("a", 8, 2)
    c.put("w", 11, 2)
    c.put("t", 15, 2)
    c.arc(18, 20, 4)
    c.platform(24, 26, 4)
    c.put("t", 25, 5)
    c.platform(27, 29, 6)
    c.put("c", 28, 7)
    c.arc(32, 34, 4)
    c.put("F", 37, 2)
    c.put("w", 40, 2)
    c.put("h", 42, 2)
    c.put("f", 44, 6)
    c.arc(46, 48, 4)
    c.platform(51, 53, 4)
    c.platform(55, 57, 6)
    c.platform(59, 61, 8)
    c.put("c", 52, 5)
    c.put("c", 56, 7)
    c.put("K", 60, 9)
    c.fill(54, 56, 2, 2, "^")
    c.arc(62, 64, 4)
    c.put("F", 67, 2)
    c.put("a", 68, 2)
    c.put("w", 70, 2)
    c.put("t", 72, 2)
    c.put("f", 74, 6)
    c.arc(76, 78, 4)
    c.platform(81, 83, 4)
    c.put("t", 82, 5)
    c.put("w", 85, 2)
    c.fill(87, 88, 2, 2, "^")
    c.put("h", 90, 2)
    c.fill(92, 92, 2, 6, "G")
    # арена босса
    c.put("a", 94, 2)
    c.put("a", 95, 2)
    c.put("B", 101, 2)
    c.put("X", 109, 2)
    c.fill(111, 111, 2, 9, "#")
    return LevelData("Уровень 3", "Реактор", c.to_rows(), par_time=170, theme=3,
                     exit_needs_boss=True, boss_range=(96, 107))


LEVELS: tuple[LevelData, ...] = (_level_1(), _level_2(), _level_3())


def get_level(index: int) -> LevelData:
    return LEVELS[index]

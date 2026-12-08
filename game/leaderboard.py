"""Таблица рекордов с сохранением в JSON-файл."""
from __future__ import annotations

import heapq
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .settings import RECORDS_FILE

MAX_NAME_LEN = 10
MAX_ENTRIES = 50


@dataclass(order=True)
class ScoreEntry:
    """Одна запись таблицы рекордов. Сравнение — по очкам, затем по времени."""
    score: int
    name: str = "PLAYER"
    level: int = 1
    won: bool = False
    seconds: int = 0
    date: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ScoreEntry":
        """Безопасно создаёт запись из словаря (с проверкой типов)."""
        return cls(
            score=int(data["score"]),
            name=str(data.get("name", "PLAYER"))[:MAX_NAME_LEN] or "PLAYER",
            level=int(data.get("level", 1)),
            won=bool(data.get("won", False)),
            seconds=int(data.get("seconds", 0)),
            date=str(data.get("date", "")),
        )


class Leaderboard:
    """Список рекордов: загрузка/сохранение, добавление, выборка лучших.

    Файл хранит JSON-массив объектов. Повреждённый файл не роняет игру:
    он переименовывается в *.bak, а таблица начинается с чистого листа.
    """

    def __init__(self, path: Path | str = RECORDS_FILE):
        self.path = Path(path)
        self.entries: list[ScoreEntry] = []
        self.load()

    # ---- файловые операции -----------------------------------------------
    def load(self) -> None:
        self.entries = []
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.entries = [ScoreEntry.from_dict(item) for item in raw]
        except (OSError, ValueError, KeyError, TypeError):
            try:
                self.path.replace(self.path.with_suffix(".bak"))
            except OSError:
                pass
            self.entries = []

    def save(self) -> None:
        """Атомарная запись: сначала во временный файл, затем os.replace."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        payload = [e.to_dict() for e in self.top(MAX_ENTRIES)]
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    # ---- операции над таблицей -------------------------------------------
    def top(self, n: int = 10) -> list[ScoreEntry]:
        """n лучших записей (куча: heapq.nlargest работает за O(N log n))."""
        return heapq.nlargest(n, self.entries, key=lambda e: (e.score, -e.seconds))

    def qualifies(self, score: int, n: int = 10) -> bool:
        """Попадает ли результат в первую n-ку."""
        best = self.top(n)
        return len(best) < n or score > best[-1].score

    def add(self, name: str, score: int, level: int, won: bool, seconds: int) -> ScoreEntry:
        """Добавляет результат и сразу сохраняет файл."""
        entry = ScoreEntry(
            score=int(score),
            name=(name.strip().upper()[:MAX_NAME_LEN] or "PLAYER"),
            level=level, won=won, seconds=int(seconds),
            date=datetime.now().strftime("%d.%m.%Y"),
        )
        self.entries.append(entry)
        self.save()
        return entry

    def rank_of(self, entry: ScoreEntry) -> int | None:
        """Место записи в общей таблице (1 — лучшее) или None."""
        for i, e in enumerate(self.top(MAX_ENTRIES), 1):
            if e is entry:
                return i
        return None

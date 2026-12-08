"""Загрузка и кеширование ресурсов (текстуры, кадры анимации, звуки)."""
from __future__ import annotations

import arcade

from .settings import IMG_DIR, SND_DIR


class Assets:
    """Хранилище ресурсов. Использует словари-кеши, чтобы каждый файл
    загружался с диска ровно один раз."""

    _textures: dict[str, arcade.Texture] = {}
    _sounds: dict[str, object] = {}
    _audio_ok = True

    # ---------------- графика ----------------
    @classmethod
    def tex(cls, name: str) -> arcade.Texture:
        """Текстура по имени файла (без расширения) из assets/images."""
        if name not in cls._textures:
            path = IMG_DIR / f"{name}.png"
            if not path.exists():
                raise FileNotFoundError(f"Нет файла ресурса: {path}")
            cls._textures[name] = arcade.load_texture(str(path))
        return cls._textures[name]

    @classmethod
    def frames(cls, prefix: str, count: int, suffix: str = "") -> list[arcade.Texture]:
        """Список кадров анимации prefix_0{suffix}, prefix_1{suffix}, ..."""
        return [cls.tex(f"{prefix}_{i}{suffix}") for i in range(count)]

    @classmethod
    def directional(cls, prefix: str, count: int) -> dict[str, list[arcade.Texture]]:
        """Кадры для обоих направлений: {'r': [...], 'l': [...]}."""
        return {side: cls.frames(prefix, count, f"_{side}") for side in ("r", "l")}

    # ---------------- звук ----------------
    @classmethod
    def play(cls, name: str, volume: float = 0.5) -> None:
        """Проигрывает звук; при отсутствии аудиоустройства игра продолжается."""
        if not cls._audio_ok:
            return
        try:
            if name not in cls._sounds:
                cls._sounds[name] = arcade.load_sound(str(SND_DIR / f"{name}.wav"))
            arcade.play_sound(cls._sounds[name], volume=volume)
        except Exception:  # noqa: BLE001 - нет аудио-бэкенда, звук не критичен
            cls._audio_ok = False

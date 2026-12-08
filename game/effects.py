"""Простая система частиц (взрывы, искры) и всплывающие сообщения."""
from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass

import arcade


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: tuple[int, int, int]


class ParticleSystem:
    """Хранит частицы в очереди ограниченной длины (deque с maxlen)."""

    def __init__(self, limit: int = 300):
        self.items: deque[Particle] = deque(maxlen=limit)

    def burst(self, x: float, y: float, color=(255, 170, 60), count: int = 16,
              speed: float = 5.0) -> None:
        for _ in range(count):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.3, 1.0) * speed
            life = random.uniform(0.3, 0.7)
            self.items.append(Particle(x, y, math.cos(a) * v, math.sin(a) * v + 1.0,
                                       life, life, random.uniform(2.5, 5.5), color))

    def update(self, dt: float) -> None:
        k = dt * 60.0
        alive: list[Particle] = []
        for p in self.items:
            p.life -= dt
            if p.life <= 0:
                continue
            p.x += p.vx * k
            p.y += p.vy * k
            p.vy -= 0.25 * k
            alive.append(p)
        self.items.clear()
        self.items.extend(alive)

    def draw(self) -> None:
        for p in self.items:
            alpha = int(255 * p.life / p.max_life)
            arcade.draw_circle_filled(p.x, p.y, p.size * (0.5 + p.life / p.max_life / 2),
                                      (*p.color, alpha))

"""Игровые объекты: иерархия классов спрайтов (ООП).

    arcade.Sprite
    ├── AnimatedSprite            — покадровая анимация по именованным состояниям
    │   ├── Player                — управляемый персонаж
    │   ├── Enemy                 — базовый враг (здоровье, вспышка при уроне)
    │   │   ├── Walker            — патрулирует платформу
    │   │   │   └── Boss          — «Страж»: патруль + стрельба веером
    │   │   ├── Flyer             — летун, конечный автомат IDLE/CHASE/RETURN
    │   │   └── Turret            — неподвижная турель
    │   ├── Pickup                — чип, ключ, аптечка, боеприпасы
    │   ├── Checkpoint            — флаг (2 состояния)
    │   └── Exit                  — портал (заблокирован / открыт)
    └── Projectile                — снаряд
        ├── PlayerBullet
        └── EnemyBullet
"""
from __future__ import annotations

import math
import random
from enum import Enum, auto
from typing import TYPE_CHECKING, Callable

import arcade

from . import settings as S
from .assets import Assets

if TYPE_CHECKING:  # только для подсказок типов, без циклических импортов
    from .session import GameSession
    from .world import Level

WHITE = (255, 255, 255, 255)
HIT_TINT = (255, 120, 120, 255)


# =========================================================================
# Базовый анимированный спрайт
# =========================================================================
class AnimatedSprite(arcade.Sprite):
    """Спрайт с несколькими состояниями; у каждого состояния — список кадров.

    Имя состояния начинается с «базового» слова (``run_r`` -> ``run``);
    по нему из словаря FPS берётся скорость воспроизведения.
    """

    FPS: dict[str, float] = {}
    DEFAULT_FPS = 8.0

    def __init__(self, frames: dict[str, list[arcade.Texture]], state: str,
                 x: float = 0.0, y: float = 0.0):
        super().__init__(frames[state][0], center_x=x, center_y=y)
        self.frames = frames
        self.anim_state = state
        self._frame = 0
        self._timer = 0.0

    def set_state(self, state: str) -> None:
        """Смена состояния: анимация начинается с первого кадра."""
        if state != self.anim_state and state in self.frames:
            self.anim_state = state
            self._frame = 0
            self._timer = 0.0
            self.texture = self.frames[state][0]

    def animate(self, dt: float) -> None:
        """Переключает кадры по таймеру."""
        frames = self.frames[self.anim_state]
        if len(frames) < 2:
            return
        fps = self.FPS.get(self.anim_state.split("_")[0], self.DEFAULT_FPS)
        step = 1.0 / fps
        self._timer += dt
        changed = False
        while self._timer >= step:
            self._timer -= step
            self._frame = (self._frame + 1) % len(frames)
            changed = True
        if changed:
            self.texture = frames[self._frame]


def _directional_frames(prefix_counts: dict[str, int], prefix: str) -> dict[str, list]:
    """Собирает словарь {'run_r': [...], 'run_l': [...]} для всех состояний."""
    out: dict[str, list] = {}
    for base, count in prefix_counts.items():
        sides = Assets.directional(f"{prefix}_{base}", count)
        for side, frames in sides.items():
            out[f"{base}_{side}"] = frames
    return out


# =========================================================================
# Игрок
# =========================================================================
class Player(AnimatedSprite):
    """Курьер-робот. Хранит здоровье, патроны, ключ и таймеры состояний."""

    FPS = {"idle": 2.5, "run": 12.0}
    WIDTH = 36
    HEIGHT = 54

    def __init__(self, x: float = 0.0, y: float = 0.0):
        frames = _directional_frames(
            {"idle": 2, "run": 4, "jump": 1, "fall": 1, "hurt": 1}, "player")
        super().__init__(frames, "idle_r", x, y)
        self.facing = "r"
        self.max_hp = S.PLAYER_MAX_HP
        self.hp = self.max_hp
        self.ammo = S.START_AMMO
        self.has_key = False
        self.invuln = 0.0
        self.hurt_timer = 0.0
        self.shoot_cd = 0.0
        self.coyote = 0.0
        self.jump_buffer = 0.0
        self.on_ground = False
        self._blink = 0.0

    # ---- управление -------------------------------------------------------
    def request_jump(self) -> None:
        """Запоминает нажатие прыжка (буфер прыжка)."""
        self.jump_buffer = S.JUMP_BUFFER

    def release_jump(self) -> None:
        """Отпускание клавиши прыжка укорачивает прыжок."""
        if self.change_y > 5:
            self.change_y *= 0.5

    def tick(self, dt: float, move_dir: int, physics: arcade.PhysicsEnginePlatformer) -> bool:
        """Обновляет управление и анимацию. Возвращает True, если был прыжок."""
        jumped = False
        self.on_ground = physics.can_jump()
        self.coyote = S.COYOTE_TIME if self.on_ground else max(0.0, self.coyote - dt)
        self.jump_buffer = max(0.0, self.jump_buffer - dt)
        self.shoot_cd = max(0.0, self.shoot_cd - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.hurt_timer = max(0.0, self.hurt_timer - dt)

        if self.hurt_timer <= 0:
            self.change_x = move_dir * S.PLAYER_SPEED
            if move_dir:
                self.facing = "r" if move_dir > 0 else "l"
            if self.jump_buffer > 0 and self.coyote > 0:
                self.change_y = S.JUMP_SPEED
                self.jump_buffer = 0.0
                self.coyote = 0.0
                jumped = True

        # выбор состояния анимации
        if self.hurt_timer > 0:
            base = "hurt"
        elif not self.on_ground:
            base = "jump" if self.change_y > 0 else "fall"
        elif abs(self.change_x) > 0.1:
            base = "run"
        else:
            base = "idle"
        self.set_state(f"{base}_{self.facing}")
        self.animate(dt)

        # мигание в состоянии неуязвимости
        if self.invuln > 0:
            self._blink += dt
            self.alpha = 110 if int(self._blink * 16) % 2 else 255
        elif self.alpha != 255:
            self.alpha = 255
        return jumped

    # ---- бой --------------------------------------------------------------
    def shoot(self) -> "PlayerBullet | None":
        """Создаёт снаряд, если есть патроны и закончилась перезарядка."""
        if self.ammo <= 0 or self.shoot_cd > 0 or self.hurt_timer > 0:
            return None
        self.ammo -= 1
        self.shoot_cd = S.SHOOT_COOLDOWN
        direction = 1 if self.facing == "r" else -1
        return PlayerBullet(self.center_x + direction * 26, self.center_y + 2, direction)

    def take_damage(self, amount: int, source_x: float) -> bool:
        """Получить урон. Возвращает False, если игрок сейчас неуязвим."""
        if self.invuln > 0:
            return False
        self.hp = max(0, self.hp - amount)
        self.invuln = S.INVULN_TIME
        self.hurt_timer = S.HURT_TIME
        self.change_y = 8.0
        self.change_x = 6.0 if self.center_x >= source_x else -6.0
        return True

    def heal(self, amount: int = 1) -> bool:
        if self.hp >= self.max_hp:
            return False
        self.hp = min(self.max_hp, self.hp + amount)
        return True

    def add_ammo(self, amount: int) -> bool:
        if self.ammo >= S.MAX_AMMO:
            return False
        self.ammo = min(S.MAX_AMMO, self.ammo + amount)
        return True

    def bounce(self) -> None:
        """Отскок после прыжка на врага."""
        self.change_y = S.STOMP_BOUNCE
        self.invuln = max(self.invuln, 0.35)   # короткая защита, пока отскакиваем от врага

    def respawn(self, x: float, bottom: float) -> None:
        """Возрождение: полное здоровье, короткая неуязвимость."""
        self.center_x = x
        self.bottom = bottom
        self.change_x = self.change_y = 0.0
        self.hp = self.max_hp
        self.invuln = 2.0
        self.hurt_timer = 0.0


# =========================================================================
# Снаряды
# =========================================================================
class Projectile(arcade.Sprite):
    """Снаряд с постоянной скоростью и временем жизни."""

    def __init__(self, texture: arcade.Texture, x: float, y: float,
                 vx: float, vy: float, ttl: float, damage: int = 1):
        super().__init__(texture, center_x=x, center_y=y)
        self.vx, self.vy = vx, vy
        self.ttl = ttl
        self.damage = damage

    def tick(self, dt: float, level: "Level") -> bool:
        """Двигает снаряд. False — снаряд нужно удалить."""
        k = dt * 60.0
        self.center_x += self.vx * k
        self.center_y += self.vy * k
        self.ttl -= dt
        return self.ttl > 0 and not level.is_solid(self.center_x, self.center_y)


class PlayerBullet(Projectile):
    def __init__(self, x: float, y: float, direction: int):
        side = "r" if direction > 0 else "l"
        super().__init__(Assets.tex(f"pbullet_{side}"), x, y,
                         S.BULLET_SPEED * direction, 0.0, S.BULLET_TTL, 1)


class EnemyBullet(Projectile):
    def __init__(self, x: float, y: float, vx: float, vy: float):
        super().__init__(Assets.tex("ebullet"), x, y, vx, vy, 3.0, 1)


# =========================================================================
# Враги
# =========================================================================
class Enemy(AnimatedSprite):
    """Базовый враг: здоровье, награда, кратковременная вспышка при уроне."""

    SCORE = 0
    MAX_HP = 1

    def __init__(self, frames, state, x, y):
        super().__init__(frames, state, x, y)
        self.hp = self.MAX_HP
        self.flash = 0.0
        self._flashing = False

    def hurt(self, amount: int = 1) -> bool:
        """Наносит урон. True — враг уничтожен."""
        self.hp -= amount
        self.flash = 0.12
        return self.hp <= 0

    def _update_flash(self, dt: float) -> None:
        self.flash = max(0.0, self.flash - dt)
        if (self.flash > 0) != self._flashing:
            self._flashing = self.flash > 0
            self.color = HIT_TINT if self._flashing else WHITE

    def tick(self, dt: float, player: Player, level: "Level") -> list[Projectile]:
        """Один шаг ИИ. Возвращает список созданных снарядов."""
        raise NotImplementedError


class Walker(Enemy):
    """Дрон-ходок: идёт вперёд, разворачивается у края платформы и у стен."""

    SCORE = S.SCORE_WALKER
    SPEED = S.WALKER_SPEED
    FPS = {"walk": 8.0}

    def __init__(self, x: float, y: float):
        frames = _directional_frames({"walk": 4}, "walker")
        super().__init__(frames, "walk_r", x, y)
        self.dir = random.choice((-1, 1))
        self.min_x = -math.inf
        self.max_x = math.inf

    def _pose(self) -> str:
        return "walk_r" if self.dir > 0 else "walk_l"

    def tick(self, dt, player, level):
        self._update_flash(dt)
        nx = self.center_x + self.dir * self.SPEED * dt * 60.0
        front = nx + self.dir * (self.width / 2 + 2)
        wall_ahead = level.is_solid(front, self.center_y)
        no_floor = not level.is_solid(front, self.bottom - 4)
        out_of_range = not (self.min_x <= nx <= self.max_x)
        if wall_ahead or no_floor or out_of_range:
            self.dir *= -1
        else:
            self.center_x = nx
        self.set_state(self._pose())
        self.animate(dt)
        return []


class FlyerState(Enum):
    IDLE = auto()     # парит на месте
    CHASE = auto()    # преследует игрока
    RETURN = auto()   # возвращается на базу


class Flyer(Enemy):
    """Дрон-летун. Поведение описано конечным автоматом из 3 состояний."""

    SCORE = S.SCORE_FLYER
    FPS = {"fly": 14.0}

    def __init__(self, x: float, y: float):
        frames = _directional_frames({"fly": 2}, "flyer")
        super().__init__(frames, "fly_r", x, y)
        self.home = (x, y)
        self.fsm = FlyerState.IDLE
        self._t = random.uniform(0, 6.28)
        self._face = "r"

    def _move_toward(self, tx: float, ty: float, speed: float, dt: float) -> float:
        dx, dy = tx - self.center_x, ty - self.center_y
        dist = math.hypot(dx, dy)
        if dist > 1e-6:
            step = min(dist, speed * dt * 60.0)
            self.center_x += dx / dist * step
            self.center_y += dy / dist * step
        if abs(dx) > 2:
            self._face = "r" if dx > 0 else "l"
        return dist

    def tick(self, dt, player, level):
        self._update_flash(dt)
        self._t += dt
        dist = math.hypot(player.center_x - self.center_x, player.center_y - self.center_y)

        if self.fsm is FlyerState.IDLE:
            self.center_y = self.home[1] + math.sin(self._t * 2.0) * 10.0
            if dist < S.FLYER_SIGHT:
                self.fsm = FlyerState.CHASE
        elif self.fsm is FlyerState.CHASE:
            self._move_toward(player.center_x, player.center_y, S.FLYER_SPEED, dt)
            if dist > S.FLYER_SIGHT * 1.7:
                self.fsm = FlyerState.RETURN
        else:  # RETURN
            d_home = self._move_toward(*self.home, S.FLYER_SPEED * 0.8, dt)
            if dist < S.FLYER_SIGHT * 0.8:
                self.fsm = FlyerState.CHASE
            elif d_home < 6:
                self.fsm = FlyerState.IDLE

        self.set_state(f"fly_{self._face}")
        self.animate(dt)
        return []


class Turret(Enemy):
    """Неподвижная турель: стреляет в сторону игрока, пока тот в зоне поражения."""

    SCORE = S.SCORE_TURRET
    MAX_HP = 3

    def __init__(self, x: float, y: float):
        frames = _directional_frames({"idle": 1, "fire": 1}, "turret")
        super().__init__(frames, "idle_r", x, y)
        self.cooldown = random.uniform(0.4, S.TURRET_COOLDOWN)
        self.fire_timer = 0.0
        self.side = "r"

    def tick(self, dt, player, level):
        self._update_flash(dt)
        self.cooldown -= dt
        self.fire_timer = max(0.0, self.fire_timer - dt)
        dx = player.center_x - self.center_x
        dy = player.center_y - self.center_y
        dist = math.hypot(dx, dy)
        self.side = "r" if dx >= 0 else "l"
        shots: list[Projectile] = []
        if dist < S.TURRET_RANGE and self.cooldown <= 0:
            self.cooldown = S.TURRET_COOLDOWN
            self.fire_timer = 0.15
            sx = 1 if self.side == "r" else -1
            vx = dx / dist * S.ENEMY_BULLET_SPEED
            vy = dy / dist * S.ENEMY_BULLET_SPEED
            shots.append(EnemyBullet(self.center_x + sx * 20, self.center_y + 2, vx, vy))
        self.set_state(f"{'fire' if self.fire_timer > 0 else 'idle'}_{self.side}")
        return shots


class Boss(Walker):
    """Босс «Страж»: патрулирует арену и стреляет веером из трёх снарядов."""

    SCORE = S.SCORE_BOSS
    MAX_HP = S.BOSS_HP
    SPEED = S.BOSS_SPEED
    FPS = {"walk": 6.0, "hurt": 6.0}

    def __init__(self, x: float, y: float):
        # Walker.__init__ собирает кадры ходока, поэтому вызываем Enemy напрямую
        frames = _directional_frames({"walk": 2, "hurt": 2}, "boss")
        Enemy.__init__(self, frames, "walk_r", x, y)
        self.dir = -1
        self.min_x = -math.inf
        self.max_x = math.inf
        self.cooldown = 1.5

    def _pose(self) -> str:
        base = "hurt" if self.flash > 0 else "walk"
        return f"{base}_{'r' if self.dir > 0 else 'l'}"

    def tick(self, dt, player, level):
        super().tick(dt, player, level)
        self.cooldown -= dt
        shots: list[Projectile] = []
        dx = player.center_x - self.center_x
        dy = player.center_y - self.center_y
        dist = math.hypot(dx, dy)
        if dist < 700 and self.cooldown <= 0:
            self.cooldown = S.BOSS_COOLDOWN
            base_angle = math.atan2(dy, dx)
            for spread in (-0.28, 0.0, 0.28):
                a = base_angle + spread
                shots.append(EnemyBullet(
                    self.center_x + (30 if dx >= 0 else -30), self.center_y + 6,
                    math.cos(a) * S.ENEMY_BULLET_SPEED, math.sin(a) * S.ENEMY_BULLET_SPEED))
        return shots


# =========================================================================
# Предметы и объекты окружения
# =========================================================================
class Pickup(AnimatedSprite):
    """Подбираемый предмет. Тип задаёт кадры; эффект — в словаре PICKUP_EFFECTS."""

    _FRAMES = {"chip": 4, "key": 2, "health": 1, "ammo": 1}
    FPS = {"idle": 10.0}

    def __init__(self, kind: str, x: float, y: float):
        frames = {"idle": Assets.frames(kind, self._FRAMES[kind])}
        super().__init__(frames, "idle", x, y)
        self.kind = kind
        if kind == "key":
            self.FPS = {"idle": 3.0}
        self._phase = random.uniform(0, 6.28)
        self._base_y = y

    def tick(self, dt: float) -> None:
        self._phase += dt * 3.0
        self.center_y = self._base_y + math.sin(self._phase) * 3.0
        self.animate(dt)


def _fx_chip(player: Player, session: "GameSession"):
    session.chips += 1
    session.score += S.SCORE_CHIP
    return f"+{S.SCORE_CHIP}", "chip"


def _fx_key(player: Player, session: "GameSession"):
    player.has_key = True
    return "Получен ключ-карта!", "pickup"


def _fx_health(player: Player, session: "GameSession"):
    return ("+1 здоровье", "pickup") if player.heal(1) else None


def _fx_ammo(player: Player, session: "GameSession"):
    return (f"+{S.AMMO_PICKUP} патронов", "pickup") if player.add_ammo(S.AMMO_PICKUP) else None


# «Тип предмета -> функция-эффект»; None означает, что предмет не подобран.
PICKUP_EFFECTS: dict[str, Callable[[Player, "GameSession"], tuple[str, str] | None]] = {
    "chip": _fx_chip, "key": _fx_key, "health": _fx_health, "ammo": _fx_ammo,
}


class Checkpoint(AnimatedSprite):
    """Контрольная точка: после касания игрок возрождается здесь."""

    def __init__(self, x: float, y: float):
        frames = {"off": Assets.frames("checkpoint_off", 1),
                  "on": Assets.frames("checkpoint_on", 1)}
        super().__init__(frames, "off", x, y)
        self.active = False

    def activate(self) -> bool:
        if self.active:
            return False
        self.active = True
        self.set_state("on")
        return True


class Exit(AnimatedSprite):
    """Портал выхода. На последнем уровне закрыт, пока жив босс."""

    FPS = {"open": 9.0}

    def __init__(self, x: float, y: float, locked: bool):
        frames = {"open": Assets.frames("exit_open", 4),
                  "locked": Assets.frames("exit_locked", 1)}
        super().__init__(frames, "locked" if locked else "open", x, y)
        self.locked = locked

    def set_locked(self, locked: bool) -> None:
        self.locked = locked
        self.set_state("locked" if locked else "open")

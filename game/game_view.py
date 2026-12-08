"""Главный игровой экран: цикл обновления, столкновения, камера, HUD."""
from __future__ import annotations

import random
from collections import deque
from enum import Enum, auto

import arcade

from . import settings as S
from .assets import Assets
from .effects import ParticleSystem
from .entities import PICKUP_EFFECTS, Enemy, Player
from .levels import LEVELS, get_level
from .session import GameSession
from .ui import Backdrop, Label, fill_rect, outline_rect
from .world import Level


class Phase(Enum):
    """Фазы игрового процесса."""
    PLAY = auto()         # обычная игра
    DYING = auto()        # короткая пауза после гибели
    LEVEL_DONE = auto()   # экран итогов уровня


class Note:
    """Всплывающее сообщение HUD (элемент очереди уведомлений)."""
    __slots__ = ("text", "color", "ttl")

    def __init__(self, text: str, color=S.C_ACCENT, ttl: float = 2.4):
        self.text, self.color, self.ttl = text, color, ttl


class GameView(arcade.View):
    """Игровой экран. Один экземпляр живёт на протяжении всей партии."""

    def __init__(self, session: GameSession | None = None):
        super().__init__()
        self.session = session or GameSession()
        self.world_cam = arcade.Camera2D()
        self.gui_cam = arcade.Camera2D()
        self.held: set[int] = set()                 # зажатые клавиши (множество)
        self.notes: deque[Note] = deque(maxlen=4)   # очередь уведомлений
        self.particles = ParticleSystem()

        self.player = Player()
        self.player_list = arcade.SpriteList()
        self.player_list.append(self.player)
        self.player_bullets = arcade.SpriteList()
        self.enemy_bullets = arcade.SpriteList()

        self.phase = Phase.PLAY
        self.phase_timer = 0.0
        self.level_time = 0.0
        self.shake = 0.0
        self.cam_x = self.cam_y = 0.0
        self.exit_warn_cd = 0.0
        self.summary_labels: list[Label] = []

        self._build_hud()
        self.load_level(self.session.level_index)

    # ===================================================================
    # Загрузка уровня
    # ===================================================================
    def load_level(self, index: int) -> None:
        data = get_level(index)
        self.session.level_index = index
        self.level = Level(data)
        self.backdrop = Backdrop(data.theme)
        self.player_bullets.clear()
        self.enemy_bullets.clear()
        self.particles.items.clear()
        self.notes.clear()

        p = self.player
        p.has_key = False
        p.ammo = max(p.ammo, S.START_AMMO)
        self.respawn_point = self.level.start
        p.respawn(*self.respawn_point)
        p.invuln = 0.5
        p.alpha = 255

        self.physics = arcade.PhysicsEnginePlatformer(
            p, walls=self.level.walls, gravity_constant=S.GRAVITY)
        self.level_time = 0.0
        self.phase = Phase.PLAY
        self.exit_warn_cd = 0.0
        self.cam_x, self.cam_y = p.center_x, p.center_y
        self._clamp_camera()
        self._apply_camera()
        self.hud_level.set(f"Ур. {index + 1}: {data.subtitle}")
        self.notes.append(Note(f"{data.name} — {data.subtitle}", S.C_WARN, 3.0))
        if data.exit_needs_boss:
            self.notes.append(Note("Найдите ключ и победите Стража!", S.C_BAD, 3.5))

    # ===================================================================
    # HUD
    # ===================================================================
    def _build_hud(self) -> None:
        top = S.SCREEN_H - 30
        self.hearts = arcade.SpriteList()
        for i in range(S.PLAYER_MAX_HP):
            self.hearts.append(arcade.Sprite(Assets.tex("heart_full"),
                                             center_x=30 + i * 36, center_y=S.SCREEN_H - 28))
        self.hud_lives = Label("", 150, top, 15, S.C_TEXT, anchor_y="center")
        self.hud_ammo = Label("", 262, top, 15, S.C_TEXT, anchor_y="center")
        self.hud_chips = Label("", 410, top, 15, S.C_TEXT, anchor_y="center")
        self.hud_score = Label("", 520, top, 15, S.C_WARN, anchor_y="center", bold=True)
        self.hud_time = Label("", 690, top, 15, S.C_TEXT, anchor_y="center")
        self.hud_level = Label("", S.SCREEN_W - 14, top, 14, S.C_DIM, "right", "center")
        self.key_icon = arcade.SpriteList()
        self.key_icon.append(arcade.Sprite(Assets.tex("key_0"),
                                           center_x=S.SCREEN_W - 28, center_y=S.SCREEN_H - 82))
        self.note_labels = [Label("", S.SCREEN_W / 2, S.SCREEN_H - 92 - i * 26, 17,
                                  S.C_ACCENT, "center", "center", bold=True)
                            for i in range(4)]
        self.boss_label = Label("СТРАЖ", S.SCREEN_W / 2, 52, 14, S.C_BAD, "center", "center", bold=True)

    def _update_hud(self) -> None:
        p, s = self.player, self.session
        for i, heart in enumerate(self.hearts):
            heart.texture = Assets.tex("heart_full" if i < p.hp else "heart_empty")
        self.hud_lives.set(f"ЖИЗНИ ×{s.lives}")
        self.hud_ammo.set(f"ПАТРОНЫ {p.ammo}")
        self.hud_chips.set(f"ЧИПЫ {s.chips}")
        self.hud_score.set(f"ОЧКИ {s.score}")
        t = int(self.level_time)
        self.hud_time.set(f"ВРЕМЯ {t // 60:02d}:{t % 60:02d}")

    def _draw_hud(self) -> None:
        fill_rect(0, S.SCREEN_W, S.SCREEN_H - 56, S.SCREEN_H, S.C_PANEL)
        self.hearts.draw()
        for lbl in (self.hud_lives, self.hud_ammo, self.hud_chips,
                    self.hud_score, self.hud_time, self.hud_level):
            lbl.draw()
        if self.player.has_key:
            self.key_icon.draw()
        for lbl, note in zip(self.note_labels, self.notes):
            alpha = int(255 * min(1.0, note.ttl / 0.6))
            lbl.set(note.text)
            lbl.set_color((*note.color[:3], max(0, min(255, alpha))))
            lbl.draw()
        boss = self.level.boss
        if boss and boss.hp > 0 and abs(boss.center_x - self.player.center_x) < 800:
            w = 360
            x0 = S.SCREEN_W / 2 - w / 2
            fill_rect(x0 - 3, x0 + w + 3, 26, 44, (0, 0, 0, 200))
            fill_rect(x0, x0 + w * boss.hp / boss.MAX_HP, 29, 41, S.C_BAD)
            self.boss_label.draw()
        if self.phase is Phase.LEVEL_DONE:
            self._draw_summary()

    def _draw_summary(self) -> None:
        fill_rect(180, S.SCREEN_W - 180, 130, S.SCREEN_H - 150, (6, 10, 26, 235))
        outline_rect(180, S.SCREEN_W - 180, 130, S.SCREEN_H - 150, S.C_ACCENT, 3)
        for lbl in self.summary_labels:
            lbl.draw()

    def _notify(self, text: str, color=S.C_ACCENT, ttl: float = 2.4) -> None:
        self.notes.append(Note(text, color, ttl))

    # ===================================================================
    # Ввод
    # ===================================================================
    def on_show_view(self) -> None:
        self.held.clear()   # после паузы не должно быть «залипших» клавиш

    def _held(self, action: str) -> bool:
        return any(k in self.held for k in S.KEY_BINDINGS[action])

    def on_key_press(self, key: int, modifiers: int) -> None:
        action = S.KEY_TO_ACTION.get(key)
        self.held.add(key)
        if self.phase is Phase.LEVEL_DONE and key in (arcade.key.ENTER, arcade.key.SPACE):
            self.phase_timer = 0.0
            return
        if action == "pause":
            from .screens import PauseView
            self.window.views.push(PauseView(self))
        elif action == "jump" and self.phase is Phase.PLAY:
            self.player.request_jump()

    def on_key_release(self, key: int, modifiers: int) -> None:
        self.held.discard(key)
        if S.KEY_TO_ACTION.get(key) == "jump":
            self.player.release_jump()

    # ===================================================================
    # Обновление
    # ===================================================================
    def on_update(self, dt: float) -> None:
        dt = min(dt, 1 / 30)
        self.particles.update(dt)
        for note in self.notes:
            note.ttl -= dt
        while self.notes and self.notes[0].ttl <= 0:
            self.notes.popleft()
        self.shake = max(0.0, self.shake - dt)
        self.exit_warn_cd = max(0.0, self.exit_warn_cd - dt)

        if self.phase is Phase.PLAY:
            self._update_play(dt)
        elif self.phase is Phase.DYING:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._after_death()
        elif self.phase is Phase.LEVEL_DONE:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._next_level()
        self._update_camera(dt)
        self._update_hud()

    def _update_play(self, dt: float) -> None:
        p, level = self.player, self.level
        self.level_time += dt

        move = int(self._held("right")) - int(self._held("left"))
        if p.tick(dt, move, self.physics):
            Assets.play("jump", 0.3)
        if self._held("shoot"):
            self._shoot()

        self.physics.update()
        if p.left < 0:
            p.left = 0
        if p.right > level.width_px:
            p.right = level.width_px

        for pickup in level.pickups:
            pickup.tick(dt)
        for ex in level.exit_list:
            ex.animate(dt)

        self._update_enemies(dt)
        self._update_projectiles(dt)
        self._check_enemy_contact()
        self._check_pickups()
        self._check_hazards()
        self._check_checkpoints()
        self._check_gate()
        self._check_exit()

        if p.hp <= 0 or p.center_y < -80:
            self._die()

    # ---------------- стрельба и враги ----------------
    def _shoot(self) -> None:
        bullet = self.player.shoot()
        if bullet:
            self.player_bullets.append(bullet)
            Assets.play("shoot", 0.25)

    def _update_enemies(self, dt: float) -> None:
        p = self.player
        for enemy in self.level.enemies:
            if abs(enemy.center_x - p.center_x) > S.ACTIVE_RADIUS:
                continue
            for shot in enemy.tick(dt, p, self.level):
                self.enemy_bullets.append(shot)

    def _update_projectiles(self, dt: float) -> None:
        level = self.level
        for bullet in list(self.player_bullets):
            if not bullet.tick(dt, level):
                self.particles.burst(bullet.center_x, bullet.center_y, (120, 230, 255), 4, 2.0)
                bullet.remove_from_sprite_lists()
                continue
            hits = arcade.check_for_collision_with_list(bullet, level.enemies)
            if hits:
                enemy = hits[0]
                bullet.remove_from_sprite_lists()
                self.particles.burst(bullet.center_x, bullet.center_y, (120, 230, 255), 6, 3.0)
                self._damage_enemy(enemy, bullet.damage)
        for bullet in list(self.enemy_bullets):
            if not bullet.tick(dt, level):
                bullet.remove_from_sprite_lists()
                continue
            if arcade.check_for_collision(bullet, self.player):
                bullet.remove_from_sprite_lists()
                self._hurt_player(bullet.center_x)

    def _damage_enemy(self, enemy: Enemy, amount: int) -> None:
        if enemy.hurt(amount):
            self._kill(enemy)
        else:
            Assets.play("hit", 0.25)

    def _kill(self, enemy: Enemy) -> None:
        self.session.score += enemy.SCORE
        self.session.kills += 1
        self.particles.burst(enemy.center_x, enemy.center_y, (255, 170, 60), 26, 6.0)
        self._notify(f"+{enemy.SCORE}", S.C_WARN, 1.2)
        Assets.play("enemy_die", 0.4)
        enemy.remove_from_sprite_lists()
        if enemy is self.level.boss and self.level.exit:
            self.level.exit.set_locked(False)
            self._notify("Страж уничтожен! Портал открыт!", S.C_ACCENT, 3.5)
            self.shake = 0.5

    def _check_enemy_contact(self) -> None:
        p = self.player
        for enemy in arcade.check_for_collision_with_list(p, self.level.enemies):
            stomp = p.change_y < -1 and p.bottom > enemy.center_y - 2
            if stomp:
                p.bounce()
                self._damage_enemy(enemy, 2)
            else:
                self._hurt_player(enemy.center_x)

    def _hurt_player(self, source_x: float) -> None:
        if self.player.take_damage(1, source_x):
            Assets.play("hit", 0.5)
            self.shake = 0.25
            self.particles.burst(self.player.center_x, self.player.center_y,
                                 (255, 90, 100), 12, 4.0)

    # ---------------- предметы и объекты ----------------
    def _check_pickups(self) -> None:
        for item in arcade.check_for_collision_with_list(self.player, self.level.pickups):
            result = PICKUP_EFFECTS[item.kind](self.player, self.session)
            if result is None:
                continue
            text, sound = result
            Assets.play(sound, 0.4)
            if item.kind != "chip":
                self._notify(text)
            self.particles.burst(item.center_x, item.center_y, (255, 225, 90), 6, 2.5)
            item.remove_from_sprite_lists()

    def _check_hazards(self) -> None:
        if arcade.check_for_collision_with_list(self.player, self.level.hazards):
            self._hurt_player(self.player.center_x + random.choice((-1, 1)))

    def _check_checkpoints(self) -> None:
        for cp in arcade.check_for_collision_with_list(self.player, self.level.checkpoints):
            if cp.activate():
                self.respawn_point = (cp.center_x, cp.bottom)
                self._notify("Контрольная точка сохранена")
                Assets.play("checkpoint", 0.4)

    def _check_gate(self) -> None:
        p = self.player
        if p.has_key and self.level.gate_near(p.center_x, p.center_y):
            self.level.open_gates()
            p.has_key = False
            self._notify("Ворота открыты!")
            Assets.play("gate", 0.4)
            self.shake = 0.2

    def _check_exit(self) -> None:
        ex = self.level.exit
        p = self.player
        # зона портала вытянута вверх, чтобы его нельзя было «перепрыгнуть»
        if ex is None or abs(p.center_x - ex.center_x) > 40 or abs(p.center_y - ex.center_y) > 160:
            return
        if ex.locked:
            if self.exit_warn_cd <= 0:
                self._notify("Портал заблокирован: победите Стража!", S.C_BAD)
                self.exit_warn_cd = 2.5
            return
        self._finish_level()

    # ---------------- смерть и завершение уровня ----------------
    def _die(self) -> None:
        self.session.lives -= 1
        self.phase = Phase.DYING
        self.phase_timer = 1.3
        self.player.alpha = 0
        self.particles.burst(self.player.center_x, max(self.player.center_y, 0), (255, 90, 100), 30, 6.0)
        Assets.play("lose", 0.5)

    def _after_death(self) -> None:
        if self.session.lives <= 0:
            self._game_over()
            return
        self.player.respawn(*self.respawn_point)
        self.player.alpha = 255
        self.enemy_bullets.clear()
        self.phase = Phase.PLAY
        self._notify("Возрождение...", S.C_WARN)

    def _finish_level(self) -> None:
        data = self.level.data
        s, p = self.session, self.player
        time_bonus = max(0, int(data.par_time - self.level_time)) * S.SCORE_TIME_BONUS
        hp_bonus = p.hp * S.SCORE_HP_BONUS
        total = S.SCORE_LEVEL + time_bonus + hp_bonus
        s.score += total
        s.total_time += self.level_time
        self.phase = Phase.LEVEL_DONE
        self.phase_timer = 6.0
        Assets.play("win", 0.5)
        cx = S.SCREEN_W / 2
        t = int(self.level_time)
        self.summary_labels = [
            Label(f"{data.name} пройден!", cx, S.SCREEN_H - 200, 28, S.C_ACCENT, "center", "center", True),
            Label(f"Время: {t // 60:02d}:{t % 60:02d}   (эталон {data.par_time} с)", cx, S.SCREEN_H - 255, 17, S.C_TEXT, "center", "center"),
            Label(f"Бонус за уровень: +{S.SCORE_LEVEL}", cx, S.SCREEN_H - 290, 17, S.C_TEXT, "center", "center"),
            Label(f"Бонус за время: +{time_bonus}", cx, S.SCREEN_H - 322, 17, S.C_TEXT, "center", "center"),
            Label(f"Бонус за здоровье: +{hp_bonus}", cx, S.SCREEN_H - 354, 17, S.C_TEXT, "center", "center"),
            Label(f"ВСЕГО ОЧКОВ: {s.score}", cx, S.SCREEN_H - 405, 24, S.C_WARN, "center", "center", True),
            Label("ENTER — продолжить", cx, 165, 15, S.C_DIM, "center", "center"),
        ]

    def _next_level(self) -> None:
        if self.session.level_index + 1 >= len(LEVELS):
            self._victory()
        else:
            self.load_level(self.session.level_index + 1)

    def _game_over(self) -> None:
        from .screens import ResultView
        seconds = self.session.total_time + self.level_time
        self.window.views.goto(ResultView(self.session, won=False, seconds=seconds))

    def _victory(self) -> None:
        from .screens import ResultView
        self.window.views.goto(ResultView(self.session, won=True, seconds=self.session.total_time))

    # ===================================================================
    # Камера
    # ===================================================================
    def _clamp_camera(self) -> None:
        half_w, half_h = S.SCREEN_W / 2, S.SCREEN_H / 2
        self.cam_x = max(half_w, min(self.cam_x, max(half_w, self.level.width_px - half_w)))
        self.cam_y = max(half_h, min(self.cam_y, max(half_h, self.level.height_px - half_h)))

    def _apply_camera(self) -> None:
        ox = oy = 0.0
        if self.shake > 0:
            ox = random.uniform(-6, 6) * self.shake * 4
            oy = random.uniform(-6, 6) * self.shake * 4
        self.world_cam.position = (self.cam_x + ox, self.cam_y + oy)

    def _update_camera(self, dt: float) -> None:
        p = self.player
        look = 70 if p.facing == "r" else -70
        k = min(1.0, dt * 5.0)
        self.cam_x += (p.center_x + look - self.cam_x) * k
        self.cam_y += (p.center_y + 40 - self.cam_y) * k
        self._clamp_camera()
        self._apply_camera()

    # ===================================================================
    # Отрисовка
    # ===================================================================
    def on_draw(self) -> None:
        self.clear()
        self.gui_cam.use()
        self.backdrop.draw(self.cam_x)

        self.world_cam.use()
        lvl = self.level
        lvl.walls.draw()
        lvl.hazards.draw()
        lvl.checkpoints.draw()
        lvl.exit_list.draw()
        lvl.pickups.draw()
        lvl.enemies.draw()
        self.player_bullets.draw()
        self.enemy_bullets.draw()
        self.player_list.draw()
        self.particles.draw()

        self.gui_cam.use()
        self._draw_hud()

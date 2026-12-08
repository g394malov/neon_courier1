"""Автоматические тесты логики игры «Neon Courier» (unittest).

Запуск из корня проекта:   python -m unittest discover -s tests -v
Графическая библиотека подменяется заглушкой tests/arcade_stub.py, поэтому
тесты работают без окна и без OpenGL.
"""
import json
import math
import sys
import tempfile
import unittest
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import arcade_stub  # noqa: E402

arcade = arcade_stub.install()

from game import settings as S  # noqa: E402
from game.assets import Assets  # noqa: E402
from game.entities import (Boss, EnemyBullet, Flyer, FlyerState, Player,  # noqa: E402
                           PICKUP_EFFECTS, PlayerBullet, Turret, Walker)
from game.game_view import GameView, Phase  # noqa: E402
from game.leaderboard import Leaderboard, ScoreEntry  # noqa: E402
from game.levels import LEVELS, LevelCanvas, SOLID_CHARS  # noqa: E402
from game.screens import LeaderboardView, MenuView, PauseView, ResultView  # noqa: E402
from game.session import GameSession  # noqa: E402
from game.view_manager import ViewManager  # noqa: E402
from game.world import Level  # noqa: E402


def make_window(tmpdir: str):
    """Создаёт окно-заглушку с менеджером экранов и таблицей рекордов."""
    win = arcade.Window(S.SCREEN_W, S.SCREEN_H, "test")
    win.views = ViewManager(win)
    win.leaderboard = Leaderboard(Path(tmpdir) / "records.json")
    return win


# ============================================================ уровни / данные
class TestLevels(unittest.TestCase):
    def test_three_levels(self):
        self.assertEqual(len(LEVELS), 3)

    def test_rows_rectangular_and_height(self):
        for lv in LEVELS:
            self.assertEqual(len(lv.rows), S.LEVEL_ROWS)
            self.assertEqual({len(r) for r in lv.rows}, {lv.width})

    def test_start_and_exit_unique(self):
        for lv in LEVELS:
            flat = "".join(lv.rows)
            self.assertEqual(flat.count("S"), 1, lv.name)
            self.assertEqual(flat.count("X"), 1, lv.name)

    def test_keys_match_gates(self):
        for lv in LEVELS:
            flat = "".join(lv.rows)
            self.assertEqual(flat.count("K") > 0, flat.count("G") > 0, lv.name)

    def test_boss_only_on_last_level(self):
        self.assertIn("B", "".join(LEVELS[2].rows))
        self.assertTrue(LEVELS[2].exit_needs_boss)
        self.assertNotIn("B", "".join(LEVELS[0].rows + LEVELS[1].rows))

    def test_canvas_rejects_overlap(self):
        c = LevelCanvas(5)
        c.put("#", 1, 1)
        with self.assertRaises(ValueError):
            c.put("c", 1, 1)
        with self.assertRaises(IndexError):
            c.put("c", 9, 1)

    def test_level_object_counts(self):
        lvl = Level(LEVELS[0])
        self.assertGreater(len(lvl.walls), 100)
        self.assertEqual(len(lvl.exit_list), 1)
        self.assertGreaterEqual(len(lvl.enemies), 3)
        self.assertIsNotNone(lvl.exit)

    def test_is_solid_and_gates(self):
        lvl = Level(LEVELS[1])
        gate = lvl.gates[0]
        self.assertTrue(lvl.is_solid(gate.center_x, gate.center_y))
        n = len(lvl.gates)
        self.assertEqual(lvl.open_gates(), n)
        self.assertFalse(lvl.is_solid(gate.center_x, gate.center_y))
        self.assertEqual(lvl.gates, [])

    def _standable(self, rows, solid, x, r):
        """Клетка, где можно стоять: пусто (нет тайла/шипов) и снизу твёрдо."""
        h = len(rows)
        ch = rows[h - 1 - r][x]
        return ((x, r) not in solid and (x, r + 1) not in solid and ch != "^"
                and (x, r - 1) in solid)

    def _reach(self, lv, remove_gates, start_cells):
        rows = lv.rows
        h = len(rows)
        solid = {(x, h - 1 - i) for i, line in enumerate(rows) for x, ch in enumerate(line)
                 if ch in SOLID_CHARS and not (remove_gates and ch == "G")}
        cells = [(x, r) for r in range(h) for x in range(lv.width)
                 if self._standable(rows, solid, x, r)]
        seen = set(start_cells)
        q = deque(start_cells)
        while q:
            x, r = q.popleft()
            for (x2, r2) in cells:
                dx, dr = abs(x2 - x), r2 - r
                ok = ((dr <= 1 and dx <= 5) or (dr == 2 and dx <= 4)
                      or (dr == 3 and dx <= 3))
                if ok:   # на пути между точками не должно быть стен (ворот)
                    lo, hi = sorted((x, x2))
                    top = max(r, r2) + 1
                    ok = not any((cx, cr) in solid for cx in range(lo + 1, hi)
                                 for cr in range(max(r, r2), top + 1))
                if ok and (x2, r2) not in seen:
                    seen.add((x2, r2))
                    q.append((x2, r2))
        return seen

    def test_no_low_ceilings_over_pits(self):
        """Над местами разбега/приземления у ям нет платформ, бьющих головой."""
        for lv in LEVELS:
            rows, h = lv.rows, lv.height
            gap = [x for x in range(lv.width) if rows[h - 1][x] == "." and rows[h - 2][x] == "."]
            for x in gap:
                for cx in range(x - 2, x + 3):
                    if 0 <= cx < lv.width:
                        for r in range(2, 8):
                            self.assertNotIn(rows[h - 1 - r][cx], SOLID_CHARS,
                                             f"{lv.name}: потолок у ямы, колонка {cx}, ряд {r}")

    def test_pits_at_most_three_wide(self):
        for lv in LEVELS:
            rows, h = lv.rows, lv.height
            run = 0
            for x in range(lv.width):
                run = run + 1 if rows[h - 1][x] == "." else 0
                self.assertLessEqual(run, 3, f"{lv.name}: яма шире 3 тайлов (колонка {x})")

    def test_levels_are_solvable(self):
        """Граф достижимости: старт -> ключ -> выход с учётом ворот."""
        for lv in LEVELS:
            rows, h = lv.rows, lv.height
            pos = {ch: [(x, h - 1 - i) for i, line in enumerate(rows)
                        for x, c in enumerate(line) if c == ch] for ch in "SKX"}
            sx, sr = pos["S"][0]
            before = self._reach(lv, False, {(sx, sr)})
            if pos["K"]:
                kx, kr = pos["K"][0]
                self.assertTrue(any(abs(x - kx) <= 1 and r == kr for x, r in before),
                                f"{lv.name}: ключ недостижим")
            xx, xr = pos["X"][0]
            after = self._reach(lv, True, {(sx, sr)})
            self.assertTrue(any(abs(x - xx) <= 1 and r == xr for x, r in after),
                            f"{lv.name}: выход недостижим")
            if pos["K"]:   # без ключа выход должен быть закрыт воротами
                self.assertFalse(any(abs(x - xx) <= 1 and r == xr for x, r in before),
                                 f"{lv.name}: выход доступен в обход ворот")


# ====================================================================== файлы
class TestLeaderboard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "r.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_save_load(self):
        lb = Leaderboard(self.path)
        lb.add("ann", 500, 2, False, 70)
        lb.add("bob", 900, 3, True, 200)
        lb2 = Leaderboard(self.path)
        self.assertEqual([e.name for e in lb2.top()], ["BOB", "ANN"])
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(len(data), 2)

    def test_top_limit_and_order(self):
        lb = Leaderboard(self.path)
        for i in range(15):
            lb.add(f"p{i}", i * 10, 1, False, 10)
        top = lb.top(10)
        self.assertEqual(len(top), 10)
        self.assertEqual([e.score for e in top], sorted((e.score for e in top), reverse=True))
        self.assertEqual(top[0].score, 140)

    def test_qualifies(self):
        lb = Leaderboard(self.path)
        self.assertTrue(lb.qualifies(0))
        for i in range(10):
            lb.add("x", 100 + i, 1, False, 1)
        self.assertFalse(lb.qualifies(50))
        self.assertTrue(lb.qualifies(1000))

    def test_corrupt_file_recovers(self):
        self.path.write_text("{ это не json", encoding="utf-8")
        lb = Leaderboard(self.path)
        self.assertEqual(lb.entries, [])
        self.assertTrue(self.path.with_suffix(".bak").exists())
        lb.add("zed", 5, 1, False, 1)
        self.assertEqual(len(Leaderboard(self.path).entries), 1)

    def test_name_normalised(self):
        lb = Leaderboard(self.path)
        e = lb.add("  averyveryverylongname ", 1, 1, False, 1)
        self.assertLessEqual(len(e.name), 10)
        self.assertEqual(lb.add("   ", 2, 1, False, 1).name, "PLAYER")

    def test_entry_dict_roundtrip(self):
        e = ScoreEntry(10, "A", 2, True, 5, "01.01.2026")
        self.assertEqual(ScoreEntry.from_dict(e.to_dict()), e)


# ================================================================== сущности
class TestEntities(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.win = make_window(self.tmp.name)
        self.level = Level(LEVELS[0])

    def tearDown(self):
        self.tmp.cleanup()

    def test_animation_state_change(self):
        p = Player(100, 200)
        t0 = p.texture
        p.set_state("run_r")
        self.assertEqual(p.anim_state, "run_r")
        before = p.texture
        p.animate(0.5)
        self.assertIsNot(p.texture, None)
        p.set_state("nonexistent")
        self.assertEqual(p.anim_state, "run_r")
        self.assertIsNot(before, t0)

    def test_player_damage_and_invuln(self):
        p = Player()
        self.assertTrue(p.take_damage(1, 0))
        self.assertEqual(p.hp, S.PLAYER_MAX_HP - 1)
        self.assertFalse(p.take_damage(1, 0))     # неуязвим
        self.assertEqual(p.hp, S.PLAYER_MAX_HP - 1)
        self.assertTrue(p.heal())
        self.assertFalse(p.heal())

    def test_player_shoot_ammo_cooldown(self):
        p = Player()
        b = p.shoot()
        self.assertIsInstance(b, PlayerBullet)
        self.assertEqual(p.ammo, S.START_AMMO - 1)
        self.assertIsNone(p.shoot())              # перезарядка
        p.shoot_cd = 0
        p.ammo = 0
        self.assertIsNone(p.shoot())

    def test_ammo_cap(self):
        p = Player()
        p.ammo = S.MAX_AMMO - 2
        self.assertTrue(p.add_ammo(8))
        self.assertEqual(p.ammo, S.MAX_AMMO)
        self.assertFalse(p.add_ammo(1))

    def test_walker_patrols_and_turns_at_edge(self):
        w = next(e for e in self.level.enemies if isinstance(e, Walker))
        p = Player(0, 500)
        w.dir = 1
        xs = []
        for _ in range(900):
            w.tick(1 / 60, p, self.level)
            xs.append(w.center_x)
        self.assertGreater(max(xs) - min(xs), 40)
        # враг не падает: под ним всегда твёрдая клетка
        self.assertTrue(self.level.is_solid(w.center_x, w.bottom - 4))

    def test_flyer_fsm(self):
        f = Flyer(500, 400)
        far, near = Player(3000, 400), Player(560, 400)
        f.tick(1 / 60, far, self.level)
        self.assertIs(f.fsm, FlyerState.IDLE)
        f.tick(1 / 60, near, self.level)
        self.assertIs(f.fsm, FlyerState.CHASE)
        x0 = f.center_x
        for _ in range(30):
            f.tick(1 / 60, near, self.level)
        self.assertGreater(f.center_x, x0)
        f.tick(1 / 60, far, self.level)
        self.assertIs(f.fsm, FlyerState.RETURN)
        for _ in range(600):
            f.tick(1 / 60, far, self.level)
        self.assertIs(f.fsm, FlyerState.IDLE)

    def test_turret_shoots_in_range_only(self):
        t = Turret(500, 300)
        t.cooldown = 0
        self.assertEqual(t.tick(1 / 60, Player(5000, 300), self.level), [])
        t.cooldown = 0
        shots = t.tick(1 / 60, Player(700, 300), self.level)
        self.assertEqual(len(shots), 1)
        self.assertIsInstance(shots[0], EnemyBullet)
        self.assertGreater(shots[0].vx, 0)

    def test_boss_fan_and_hp(self):
        b = Boss(500, 300)
        b.cooldown = 0
        shots = b.tick(1 / 60, Player(700, 300), self.level)
        self.assertEqual(len(shots), 3)
        self.assertEqual(b.hp, S.BOSS_HP)
        self.assertFalse(b.hurt(2))
        self.assertTrue(Boss(0, 0).hurt(S.BOSS_HP))

    def test_projectile_dies_on_wall_and_ttl(self):
        wall = self.level.walls[0]
        b = PlayerBullet(wall.center_x - 20, wall.center_y, 1)
        alive = True
        for _ in range(10):
            alive = b.tick(1 / 60, self.level)
            if not alive:
                break
        self.assertFalse(alive)
        b2 = PlayerBullet(200, 400, 1)
        for _ in range(100):
            if not b2.tick(1 / 60, self.level):
                break
        self.assertLessEqual(b2.ttl, 0.1)

    def test_pickup_effects(self):
        p, s = Player(), GameSession()
        msg, snd = PICKUP_EFFECTS["chip"](p, s)
        self.assertEqual((s.chips, s.score), (1, S.SCORE_CHIP))
        PICKUP_EFFECTS["key"](p, s)
        self.assertTrue(p.has_key)
        self.assertIsNone(PICKUP_EFFECTS["health"](p, s))   # здоровье полное
        p.hp = 1
        self.assertIsNotNone(PICKUP_EFFECTS["health"](p, s))
        self.assertEqual(p.hp, 2)


# ===================================================================== физика
class TestPhysicsNumbers(unittest.TestCase):
    """Проверка, что параметры прыжка позволяют преодолевать препятствия."""

    def test_jump_height_and_gap(self):
        win = arcade.Window()
        lvl = Level(LEVELS[0])
        p = Player()
        p.center_x, p.bottom = 3 * S.TILE, 2 * S.TILE
        phys = arcade.PhysicsEnginePlatformer(p, walls=lvl.walls, gravity_constant=S.GRAVITY)
        for _ in range(3):
            phys.update()
        self.assertTrue(phys.can_jump())
        start = p.bottom
        p.change_y = S.JUMP_SPEED
        apex = start
        for _ in range(60):
            phys.update()
            apex = max(apex, p.bottom)
        self.assertGreater(apex - start, 3 * S.TILE)       # платформы на 3 тайла достижимы
        self.assertLess(apex - start, 4 * S.TILE)          # ворота (5 тайлов) непроходимы

    def test_cross_three_wide_pit(self):
        win = arcade.Window()
        lvl = Level(LEVELS[0])
        p = Player()
        p.center_x, p.bottom = 21.95 * S.TILE, 2 * S.TILE  # у края ямы (колонки 22..24)
        phys = arcade.PhysicsEnginePlatformer(p, walls=lvl.walls, gravity_constant=S.GRAVITY)
        for _ in range(3):
            phys.update()
        p.change_x = S.PLAYER_SPEED
        p.change_y = S.JUMP_SPEED
        for _ in range(80):
            phys.update()
        self.assertGreater(p.center_x, 25 * S.TILE)
        self.assertGreater(p.bottom, 1.9 * S.TILE)         # не провалился


# ================================================================== интеграция
class TestGameFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.win = make_window(self.tmp.name)
        self.gv = GameView(GameSession())
        self.win.views.goto(self.gv)

    def tearDown(self):
        self.tmp.cleanup()

    def run_frames(self, n):
        for _ in range(n):
            self.gv.on_update(1 / 60)
            self.gv.on_draw()

    def test_player_lands_and_moves(self):
        self.run_frames(10)
        self.assertTrue(self.gv.player.on_ground)
        x0 = self.gv.player.center_x
        self.gv.on_key_press(arcade.key.RIGHT, 0)
        self.run_frames(60)
        self.assertGreater(self.gv.player.center_x, x0 + 200)
        self.gv.on_key_release(arcade.key.RIGHT, 0)
        self.run_frames(5)
        self.assertEqual(self.gv.player.change_x, 0)

    def test_jump_changes_animation_state(self):
        self.run_frames(10)
        self.gv.on_key_press(arcade.key.UP, 0)
        self.run_frames(4)
        self.assertTrue(self.gv.player.anim_state.startswith("jump"))
        self.run_frames(50)
        self.assertTrue(self.gv.player.anim_state.startswith(("idle", "run")))

    def test_shooting_creates_and_consumes(self):
        self.run_frames(5)
        ammo = self.gv.player.ammo
        self.gv.on_key_press(arcade.key.SPACE, 0)
        self.run_frames(2)
        self.gv.on_key_release(arcade.key.SPACE, 0)
        self.assertEqual(self.gv.player.ammo, ammo - 1)
        self.assertGreaterEqual(len(self.gv.player_bullets), 1)

    def test_bullet_kills_walker_and_scores(self):
        walker = next(e for e in self.gv.level.enemies if isinstance(e, Walker))
        p = self.gv.player
        p.center_x = walker.center_x - 200
        p.bottom = walker.bottom
        p.facing = "r"
        self.run_frames(3)
        walker.dir = 1
        before = self.gv.session.score
        self.gv.on_key_press(arcade.key.X, 0)
        self.run_frames(60)
        self.gv.on_key_release(arcade.key.X, 0)
        self.assertGreaterEqual(self.gv.session.score, before + S.SCORE_WALKER)
        self.assertNotIn(walker, self.gv.level.enemies)

    def test_stomp_kills_walker(self):
        walker = next(e for e in self.gv.level.enemies if isinstance(e, Walker))
        p = self.gv.player
        p.center_x, p.bottom = walker.center_x, walker.top + 30
        p.change_y = -6
        self.run_frames(6)
        self.assertNotIn(walker, self.gv.level.enemies)
        self.assertEqual(self.gv.session.kills, 1)

    def test_enemy_contact_hurts(self):
        walker = next(e for e in self.gv.level.enemies if isinstance(e, Walker))
        p = self.gv.player
        p.invuln = 0.0
        p.center_x, p.center_y = walker.center_x, walker.center_y
        p.change_y = 0
        self.gv.on_update(1 / 60)
        self.assertEqual(p.hp, S.PLAYER_MAX_HP - 1)

    def test_pickup_chip_and_ammo(self):
        chip = next(i for i in self.gv.level.pickups if i.kind == "chip")
        p = self.gv.player
        p.center_x, p.center_y = chip.center_x, chip.center_y
        self.gv.on_update(1 / 60)
        self.assertEqual(self.gv.session.chips, 1)
        self.assertNotIn(chip, self.gv.level.pickups)

    def test_checkpoint_and_respawn(self):
        cp = self.gv.level.checkpoints[0]
        p = self.gv.player
        p.center_x, p.bottom = cp.center_x, cp.bottom
        self.gv.on_update(1 / 60)
        self.assertTrue(cp.active)
        self.assertAlmostEqual(self.gv.respawn_point[0], cp.center_x)
        p.center_y = -500                          # падение в яму
        self.gv.on_update(1 / 60)
        self.assertIs(self.gv.phase, Phase.DYING)
        self.assertEqual(self.gv.session.lives, S.PLAYER_LIVES - 1)
        self.run_frames(100)
        self.assertIs(self.gv.phase, Phase.PLAY)
        self.assertAlmostEqual(p.center_x, cp.center_x, delta=2)
        self.assertEqual(p.hp, S.PLAYER_MAX_HP)

    def test_game_over_goes_to_result_and_saves_record(self):
        self.gv.session.lives = 1
        self.gv.session.score = 777
        self.gv.player.center_y = -500
        self.gv.on_update(1 / 60)
        self.run_frames(100)
        view = self.win.current_view
        self.assertIsInstance(view, ResultView)
        self.assertFalse(view.won)
        for k in (arcade.key.A, arcade.key.N, arcade.key.N, arcade.key.KEY_7):
            view.on_key_press(k, 0)
        self.assertEqual(view.name, "ANN7")
        view.on_key_press(arcade.key.BACKSPACE, 0)
        view.on_key_press(arcade.key.ENTER, 0)
        self.assertIsInstance(self.win.current_view, LeaderboardView)
        saved = Leaderboard(self.win.leaderboard.path).top()
        self.assertEqual((saved[0].name, saved[0].score), ("ANN", 777))
        self.win.current_view.on_draw()

    def test_level_progression_and_victory(self):
        for expected in (1, 2):
            ex = self.gv.level.exit
            self.gv.player.center_x, self.gv.player.center_y = ex.center_x, ex.center_y
            self.gv.on_update(1 / 60)
            self.assertIs(self.gv.phase, Phase.LEVEL_DONE)
            self.assertGreater(self.gv.session.score, 0)
            self.gv.on_key_press(arcade.key.ENTER, 0)
            self.run_frames(3)
            self.assertEqual(self.gv.session.level_index, expected)
            self.assertIs(self.gv.phase, Phase.PLAY)
        # уровень 3: портал закрыт до победы над боссом
        lvl = self.gv.level
        self.assertTrue(lvl.exit.locked)
        self.gv.player.center_x, self.gv.player.center_y = lvl.exit.center_x, lvl.exit.center_y
        self.gv.on_update(1 / 60)
        self.assertIs(self.gv.phase, Phase.PLAY)
        boss = lvl.boss
        self.assertIsNotNone(boss)
        self.gv._damage_enemy(boss, S.BOSS_HP)
        self.assertFalse(lvl.exit.locked)
        self.gv.player.center_x, self.gv.player.center_y = lvl.exit.center_x, lvl.exit.center_y
        self.gv.on_update(1 / 60)
        self.assertIs(self.gv.phase, Phase.LEVEL_DONE)
        self.gv.on_key_press(arcade.key.ENTER, 0)
        self.run_frames(3)
        end = self.win.current_view
        self.assertIsInstance(end, ResultView)
        self.assertTrue(end.won)
        self.assertGreater(end.session.score, S.SCORE_BOSS)

    def test_key_opens_gate(self):
        self.gv.load_level(1)
        self.run_frames(3)
        lvl = self.gv.level
        gate = lvl.gates[0]
        self.gv.player.has_key = True
        self.gv.player.center_x = gate.center_x - 50
        self.gv.player.bottom = gate.bottom
        self.gv.on_update(1 / 60)
        self.assertEqual(lvl.gates, [])
        self.assertFalse(self.gv.player.has_key)

    def test_pause_stack(self):
        self.gv.on_key_press(arcade.key.ESCAPE, 0)
        self.assertIsInstance(self.win.current_view, PauseView)
        self.assertEqual(len(self.win.views.stack), 2)
        self.win.current_view.on_draw()
        self.win.current_view.on_key_press(arcade.key.ESCAPE, 0)
        self.assertIs(self.win.current_view, self.gv)
        self.assertEqual(len(self.win.views.stack), 1)

    def test_camera_follows_and_clamps(self):
        p = self.gv.player
        p.center_x = 2000
        self.run_frames(120)
        cx = self.gv.world_cam.position[0]
        self.assertGreater(cx, 1500)
        self.assertLessEqual(cx, self.gv.level.width_px - S.SCREEN_W / 2 + 1e-6 + 30)
        p.center_x = 100
        self.run_frames(240)
        self.assertAlmostEqual(self.gv.cam_x, S.SCREEN_W / 2, delta=1)

    def test_all_levels_run_for_many_frames(self):
        for i in range(3):
            self.gv.load_level(i)
            self.gv.on_key_press(arcade.key.RIGHT, 0)
            for f in range(900):
                if f % 25 == 0:
                    self.gv.on_key_press(arcade.key.UP, 0)
                self.gv.on_update(1 / 60)
                self.gv.on_draw()
                if self.win.current_view is not self.gv:
                    break
            self.assertTrue(math.isfinite(self.gv.player.center_x))
            if self.win.current_view is not self.gv:
                self.win.views.goto(self.gv)


class TestMenus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.win = make_window(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_menu_navigation(self):
        m = MenuView()
        self.win.views.goto(m)
        for _ in range(3):
            m.on_update(0.1)
            m.on_draw()
        m.on_key_press(arcade.key.DOWN, 0)
        self.assertEqual(m.menu.index, 1)
        self.assertTrue(m.menu.buttons[1].hover)
        self.assertFalse(m.menu.buttons[0].hover)
        m.on_key_press(arcade.key.ENTER, 0)       # РЕКОРДЫ
        self.assertIsInstance(self.win.current_view, LeaderboardView)
        self.win.current_view.on_draw()
        self.win.current_view.on_key_press(arcade.key.ESCAPE, 0)
        self.assertIs(self.win.current_view, m)

    def test_mouse_hover_changes_texture(self):
        m = MenuView()
        self.win.views.goto(m)
        b = m.menu.buttons[2]
        m.on_mouse_motion(b.sprite.center_x, b.sprite.center_y, 0, 0)
        self.assertEqual(m.menu.index, 2)
        self.assertIn("hover", b.sprite.texture.path)

    def test_start_game_from_menu(self):
        m = MenuView()
        self.win.views.goto(m)
        m.on_key_press(arcade.key.ENTER, 0)       # ИГРАТЬ
        self.assertIsInstance(self.win.current_view, GameView)


class TestAssets(unittest.TestCase):
    def test_all_textures_used_exist(self):
        arcade_stub.install()
        for name in ("tile_top", "tile_fill", "tile_platform", "spikes", "gate",
                     "bg_1", "bg_2", "bg_3", "far_1", "far_2", "far_3",
                     "heart_full", "heart_empty", "ebullet", "button_normal", "button_hover"):
            Assets.tex(name)
        self.assertEqual(len(Assets.frames("chip", 4)), 4)
        self.assertEqual(set(Assets.directional("player_run", 4)), {"r", "l"})


if __name__ == "__main__":
    unittest.main(verbosity=2)

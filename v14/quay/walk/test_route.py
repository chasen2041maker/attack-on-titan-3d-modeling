"""河岸步行的离线回归。路网从两期的实际规格表读取，无需模型或 Blender。"""

import json
from math import dist, isclose, hypot, pi
from pathlib import Path
import tempfile
import unittest

from layout.generate import read_inputs, roads_for
from quay.walk import guide, package, route


def layout():
    spec, cfg = read_inputs()
    plan = dict(lots=[], roads=[*spec["streets"]["roads"], *roads_for(cfg)])
    invalidated = [(149, 155), (150, 155), (150, 156), (149, 156)]
    return plan, {}, [invalidated]


class RiverWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = package.compose(*layout())

    def setUp(self):
        self.nav = route.viewer(self.data)

    def test_support(self):
        y = route.BRIDGE_Y
        self.assertAlmostEqual(self.nav.floor(130, y), 2.30)
        self.assertAlmostEqual(self.nav.floor(159.5, y), 0.0)
        self.assertAlmostEqual(self.nav.floor(111.4, 54.0), -0.06)
        self.assertAlmostEqual(self.nav.floor(149, 160), 0.0)
        self.assertAlmostEqual(self.nav.floor(149, 162), -0.05118, places=5)
        self.assertGreater(self.nav.floor(149, 165), self.nav.floor(149, 162))
        self.assertIsNotNone(self.nav.place(149.2, 155), "临时样板围墙已拆除")

    def test_quay_steps_both_banks(self):
        for edge, sign, centers in (
            (115.46, 1, route.WEST_STAIRS),
            (144.54, -1, route.CARGO_Y),
        ):
            for y in centers:
                eye = self.nav.place(edge - 0.2 * sign, y)
                for n in range(6):
                    x = edge + sign * (n + 0.5) * 0.35
                    eye = self.nav.advance(eye, x - eye[0], 0)
                    self.assertAlmostEqual(eye[0], x)
                    self.assertAlmostEqual(eye[2], 1.65 - (n + 1) * 0.16)
                eye = self.nav.advance(eye, -sign * 2.24, 0)
                self.assertAlmostEqual(eye[2], 1.65 - 0.06)

    def test_bridge_rejects_side_exit_and_water(self):
        origin = self.nav.place(130, route.BRIDGE_Y)
        for sign in (-1, 1):
            actual = self.nav.advance(origin, 0, sign * 12)
            self.assertLess(abs(actual[1] - origin[1]), 2.5)
            self.assertGreater(abs(actual[1] - origin[1]), 2.0)
        self.assertIsNone(self.nav.place(130, 79))
        self.assertIsNone(self.nav.place(117.80, 55))
        self.assertIsNone(self.nav.place(190, route.BRIDGE_Y))
        self.assertIsNone(self.nav.place(149, 171))

    def test_views_and_turns(self):
        self.assertEqual(len(route.VIEWS), 7)
        for key in route.VIEWS:
            eye, direction = route.pose(self.data, key)
            self.assertAlmostEqual(hypot(*direction), 1.0)
            self.assertEqual(eye, self.nav.place(*eye[:2]))
        points = route.turn_path()
        current = self.nav.place(*points[0])
        for x, y in points[1:]:
            old = self.nav.cells.center
            current = self.nav.advance(current, x - current[0], y - current[1])
            self.assertNotEqual(old, self.nav.cells.center)
            self.assertLess(dist(current[:2], (x, y)), 1e-5)

    def test_both_directions_and_variable_framerate(self):
        path = self.data["path"]
        total = sum(dist(a, b) for a, b in zip(path, path[1:]))
        self.assertGreater(total, 400)
        for way in (path, path[::-1]):
            tour = guide.Tour(self.nav, way)
            moves = 0
            while not tour.complete and moves < 5000:
                self.assertLessEqual(abs(tour.heading()), pi)
                tour.advance((0.03, 0.4, 0.07, 0.12)[moves % 4])
                moves += 1
            self.assertTrue(tour.complete)
            self.assertTrue(isclose(dist(tour.eyes[:2], way[-1]), 0, abs_tol=1e-6))
        self.assertGreater(guide.turn(pi - 0.01, -pi + 0.1, 0.04), pi)

    def test_east_turn_float_roundoff(self):
        """步长累加会越过东端数十皮米，不能因此中断导览。"""
        for distance in (0.45, 410):
            tour = guide.Tour(self.nav, self.data["path"])
            for _ in range(1000):
                tour.advance(distance)
                if tour.complete:
                    break
            self.assertTrue(tour.complete)
            self.assertLess(dist(tour.eyes[:2], self.data["path"][-1]), 1e-6)

    def test_bad_tour(self):
        for points in ([], [(0, 1), (0, 1)], [(30, 30), (31, 30)]):
            with self.assertRaises(ValueError):
                guide.Tour(self.nav, points)
        tour = guide.Tour(self.nav, [(130, route.BRIDGE_Y), (130, 80)])
        with self.assertRaises(ValueError):
            tour.advance(-1.0)
        with self.assertRaises(ValueError):
            tour.advance(10.0)

    def test_packaged_start_is_offline(self):
        names = ("plan.json", "house_colliders.json", "street_blockers.json")
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for file, data in zip(names, layout()):
                (root / file).write_text(json.dumps(data), encoding="utf8")
            package.assemble(root)
            folder = root / "walk"
            self.assertTrue((root / "Start-Walk.cmd").is_file())
            for filename in (
                *package.FILES,
                "navigation.py",
                "street_height.py",
                "waterfront_height.py",
            ):
                self.assertTrue((folder / filename).is_file())
            self.assertEqual(len(route.load(folder)["path"]), len(self.data["path"]))
            (folder / "quay.json").write_text('{"blockers":[]}', encoding="utf8")
            with self.assertRaises(ValueError):
                route.load(folder)

    def test_rejects_incomplete_inputs(self):
        plan, houses, details = layout()
        with self.assertRaises(ValueError):
            package.compose(plan, {}, [])
        with self.assertRaises(ValueError):
            package.compose(plan, {"unknown": []}, details)
        plan["roads"] = [road for road in plan["roads"] if road["id"] != "east_bank"]
        with self.assertRaises(ValueError):
            package.compose(plan, houses, details)

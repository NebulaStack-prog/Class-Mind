import unittest
from copy import deepcopy
from spatial import Room, Policy, LIMIT, COUNT, SEATS, position


class SpatialTests(unittest.TestCase):
    def test_matched_inputs(self):
        a, b = [Room(Policy(m), 4, 7) for m in "DB"]
        self.assertEqual(a.hard, b.hard)
        for x, y in zip(a.students, b.students):
            self.assertEqual(x.draws, y.draws)
            self.assertEqual(x.skill, y.skill)
        self.assertNotEqual(a.hard, Room(Policy("D"), 4, 7, True).hard)

    def test_training_and_frozen_replay(self):
        for m in "DB":
            p = Policy(m)
            for i in range(3):
                Room(p, 3, i, True).run()
            self.assertEqual(p.episodes, 3)
            self.assertTrue(all(p.tables))
            self.assertEqual(bool(p.teacher), m == "D")
            before = deepcopy(p)
            a, b = Room(p), Room(p)
            self.assertEqual(a.run(), b.run())
            self.assertEqual(a.events, b.events)
            self.assertEqual(p, before)

    def test_timing(self):
        a = Room(Policy("D"))
        for _ in range(27):
            a.step()
        self.assertGreater(len(set(s.answered for s in a.students)), 1)
        while not a.done:
            a.step()
            if a.checked is not None:
                self.assertTrue(a.visible(a.checked))
        self.assertLessEqual(a.time, LIMIT)
        self.assertTrue(all(0 <= s.score <= s.answered <= COUNT for s in a.students))
        end = a.metrics()
        a.step()
        self.assertEqual(end, a.metrics())
        self.assertLessEqual(a.hits + a.misses, end[1])

    def test_consequences(self):
        for warned in [False, True]:
            a = Room(Policy("B"))
            a.step()
            self.assertIsNotNone(a.checked)
            s = a.students[a.checked]
            s.phase = "Телефон"
            s.used_phone = True
            s.warned = warned
            s.remaining = 3
            s.score = 4
            a.step()
            self.assertTrue(s.warned)
            self.assertEqual(s.status == "Удалён", warned)
            self.assertEqual(s.score, 0 if warned else 4)

    def test_route_clear(self):
        for t in range(LIMIT):
            x, y = position(t)
            self.assertFalse(any(abs(x - u) < 22 and abs(y - v) < 14 for u, v in SEATS))

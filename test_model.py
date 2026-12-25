import unittest
from copy import deepcopy
from unittest.mock import patch
from patrol import pose, visible, seats
from model import Config, Room, compare


class TestModel(unittest.TestCase):
    def test_batch_and_bound(self):
        r = Room(Config(size=1, risk=0), 2)
        r.step()
        r.step()
        self.assertEqual(r.students[0].answered, 0)
        r.step()
        self.assertEqual(r.students[0].answered, 3)
        r.run(0)
        self.assertEqual((r.time, r.students[0].score, r.students[0].answered), (102, 100, 100))

    @patch("model.visible", lambda route,n,t: (True,)*n)
    def test_removal(self):
        r = Room(Config(size=30, risk=100, gentle=False), 2)
        self.assertEqual(r.run(0)[:2], (0, 100))
        self.assertEqual(r.time, 3)

    @patch("model.visible", lambda route,n,t: (True,)*n)
    def test_alert(self):
        r = Room(Config(size=2, risk=100, gentle=False))
        r.choose = lambda i, s: 1 if i == 0 else 0
        for _ in range(3):
            r.step()
        self.assertEqual(r.alert, .04)
        self.assertEqual(r.students[1].status, "Пишет")
        r.step()
        self.assertLess(r.alert, .04)

    @patch("model.visible", lambda route,n,t: (True,)*n)
    def test_warning(self):
        r = Room(Config(size=1, risk=100), 2)
        for _ in range(3):
            r.step()
        self.assertTrue(r.students[0].warned)
        self.assertFalse(r.done)
        self.assertEqual(r.students[0].answered, 0)
        self.assertEqual(r.run(0)[1], 100)
        self.assertEqual(r.time, 6)

    def test_field(self):
        for route in range(3):
            r=Room(Config(route=route,risk=100,gentle=False),2)
            for _ in range(3):
                r.step()
            self.assertEqual([s.status=="Удалён" for s in r.students],list(visible(route,30,3)))
        self.assertTrue(any(visible(0,30,3)))
        self.assertFalse(all(visible(0,30,3)))

    def test_paths(self):
        self.assertEqual(len({pose(j,20) for j in range(3)}),3)
        for route in range(3):
            for t in range(1200):
                x,y,_=pose(route,t/4)
                self.assertTrue(all(abs(x-u)>23 or abs(y-v)>19 for u,v in seats(30)))

    def test_deadline(self):
        for limit in (1, 2, 3, 5, 180, 300):
            r = Room(Config(size=1, limit=limit), 1)
            r.run(0)
            self.assertLessEqual(r.time, limit)
            self.assertEqual(r.students[0].answered, min(100, limit // 2))

    def test_practice(self):
        self.assertNotIn(2, Room().options())
        r = Room(Config(size=1, hints=True, goal=1), 3)
        r.run(2)
        self.assertEqual(r.students[0].counts, [0, 0, 60])
        self.assertGreater(r.students[0].skill, 0)
        r.reset(3)
        self.assertEqual(r.students[0].skill, 0)

    def test_learning_and_evaluation(self):
        r = Room(Config(size=3))
        for i in range(10):
            r.run(i, True)
        snapshot = deepcopy(r.tables)
        self.assertTrue(all(snapshot))
        self.assertIsNot(r.tables[0], r.tables[1])
        self.assertEqual(compare(r, 2), compare(r, 2))
        self.assertEqual(snapshot, r.tables)

    def test_reproducibility(self):
        a, b = Room(), Room()
        self.assertEqual(a.run(3, True), b.run(3, True))
        self.assertEqual(a.tables, b.tables)


if __name__ == "__main__":
    unittest.main()

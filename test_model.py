import unittest
from copy import deepcopy

from model import QUESTIONS, SIZE, Prediction, Room, Study, update


class Tests(unittest.TestCase):
    def test_levels(self):
        study = Study()
        initial = study.rooms[0].confidence.copy()
        for r in study.rooms:
            self.assertEqual(sorted(r.skills), sorted([0.45, 0.60, 0.75] * 6))
            self.assertEqual(r.confidence, initial)
            for k, p, c in zip(r.skills, r.success, r.confidence):
                self.assertAlmostEqual(p - k, (-0.18 if r.difficulty else 0.18))
                self.assertLessEqual(abs(c - p), 0.120001)
            skills = list(r.skills)
            r.reset(777)
            self.assertEqual([s.skill for s in r.students], skills)

    def test_legacy(self):
        r = Room(variant=0)
        self.assertEqual(r.success, [0.25] * SIZE)
        self.assertEqual(len(r.observe(0)), 4)
        self.assertEqual(r.prediction.strategy, -1)
        self.assertIsNone(r.difficulty)

    def test_coverage(self):
        r = Room()
        r.respond = lambda i, state: 0
        r.run(0)
        self.assertEqual(r.metrics()[12:], (0, 18))
        self.assertLessEqual(max(r.attention) - min(r.attention), 3)
        self.assertEqual(sum(r.used), QUESTIONS)
        r.active = [r.recent[-1][0]]
        self.assertEqual(r.predict().target, r.active[0])

    def test_decay(self):
        r = Room()
        r.reset(0, True)
        key = r.prediction.context
        r.memory.counts[key] = [1, 2]
        r.respond = lambda i, state: 0
        r.step()
        self.assertEqual(r.memory.counts[key], [0.98, 2.96])

    def test_independent_variants(self):
        for v in range(4):
            r = Room(variant=v)
            self.assertEqual(len(r.observe(0)), 4 + (v & 1))
            self.assertEqual(r.prediction.strategy >= 0, bool(v & 2))
            r.respond = lambda i, state, room=r: room.time % 2 if room.time < 2 else 1
            r.step()
            r.step()
            self.assertEqual(r.metrics()[10], 1)

    def test_population(self):
        r = Room()
        self.assertEqual(len(r.students), 18)
        self.assertEqual(len({id(t) for t in r.memory.pupils}), 18)

    def test_update(self):
        q = {0: [5.0, 0.0]}
        update(q, 0, 0, 1, 8, 2, 0.18, 1.0)
        self.assertAlmostEqual(q[0][0], 5.72)

    def test_two_strikes(self):
        r = Room()
        r.respond = lambda i, state: int(i == 0)
        r.students[0].score = 7
        for warning in (False, True):
            r.prediction = Prediction(0, 0.5, (0, warning), r.last)
            r.step()
            self.assertEqual(r.students[0].score, 0 if warning else 7)
        self.assertNotIn(0, r.active)
        self.assertEqual(r.students[0].status, "Удалён")
        self.assertEqual(r.hits, 2)
        r.step()
        self.assertEqual(r.students[0].answered, 2)

    def test_hidden_miss(self):
        r = Room()
        r.reset(0, True)
        target = r.prediction.target
        context = r.prediction.context
        r.respond = lambda i, state: int(i != target)
        r.step()
        self.assertEqual(r.memory.counts, {context: [0, 1]})
        self.assertAlmostEqual(r.reward, -0.85)
        self.assertEqual(r.correct, 1)
        self.assertEqual(r.hits, 0)

    def test_teacher_cannot_read_private_fields(self):
        a, b = Room(), Room()
        for s in b.students:
            s.phones = 90
            s.action = 1
            s.score = 85
        b.memory.pupils[0][0] = [1, 2]
        self.assertEqual(a.predict(), b.predict())

    def test_before_response(self):
        r = Room()
        prediction = r.prediction
        r.respond = lambda i, state: int(i == prediction.target)
        r.step()
        self.assertEqual(r.history[0], (prediction, 1, 1.0))
        self.assertEqual(r.correct, 0)

    def test_forecast(self):
        r = Room()
        r.active = [4]
        r.memory.counts[r.context(4)] = [7, 8]
        self.assertEqual(r.predict().probability, 0.8)
        r.students[4].warned = True
        self.assertEqual(r.predict().probability, 0.5)

    def test_everyone_removed(self):
        r = Room()
        r.respond = lambda i, state: 1
        r.run(0)
        self.assertEqual(r.time, 2 * SIZE)
        self.assertEqual(r.metrics()[:3], (0, 100, 100))
        self.assertIsNone(r.prediction)

    def test_horizon(self):
        r = Room()
        r.respond = lambda i, state: 0
        r.run(0)
        self.assertEqual(r.time, QUESTIONS)
        self.assertEqual(r.correct, 100)
        self.assertTrue(all(s.status == "Завершил" for s in r.students))
        r.step()
        self.assertEqual(r.time, QUESTIONS)

    def test_five_conditions(self):
        study = Study()
        study.train(2)
        for i, r in enumerate(study.rooms):
            self.assertEqual(any(r.memory.pupils), i in (1, 3, 4))
            self.assertEqual(bool(r.memory.teacher), bool(i & 2))
            self.assertEqual(bool(r.memory.counts), i in (2, 3, 4))

    def test_fixed_rule(self):
        for v in range(4):
            r = Room(4, variant=v)
            r.run(0, True)
            self.assertTrue(any(r.memory.pupils))
            self.assertTrue(r.memory.counts)
            self.assertFalse(r.memory.teacher)
            self.assertEqual(r.used, [r.time, 0, 0])

    def test_same_constraints(self):
        for m in [3, 4]:
            r = Room(m)
            r.memory.teacher[r.teacher_state()] = [1, 0, 0]
            r.recent = [(0, 0)]
            r.attention[1] = 3
            for i, h in enumerate([99, 98, 97]):
                r.memory.counts[r.context(i)] = [h, 100]
            self.assertEqual(r.predict().target, 2)

    def test_matched_teacher(self):
        d, e = Room(3), Room(4)
        for t in range(100):
            d.memory.teacher[d.teacher_state()] = [1, 0, 0]
            # Match tie-breaking by making the maximum unique.
            for i in d.active:
                for r in (d, e):
                    r.memory.counts[r.context(i)] = [i, 18]
            d.prediction, e.prediction = d.predict(), e.predict()
            self.assertEqual(d.prediction, e.prediction)
            d.step()
            e.step()
            self.assertEqual(d.metrics(), e.metrics())
            if d.done:
                break

    def test_frozen(self):
        study = Study()
        study.train(3)
        before = deepcopy([r.memory for r in study.rooms])
        sample = study.evaluate(2)
        study.demo(3).run(90000)
        self.assertEqual(sample, study.evaluate(2))
        self.assertEqual(before, [r.memory for r in study.rooms])

    def test_reproducible_batches(self):
        a, b = Study(), Study()
        a.train(2)
        b.train(1)
        b.train(1)
        self.assertEqual(a.curves, b.curves)
        self.assertEqual(a.evaluate(2), b.evaluate(2))

    def test_accounting(self):
        for mode in range(5):
            r = Room(mode)
            r.run(10)
            self.assertEqual(sum(s.checks for s in r.students), r.time)
            self.assertEqual(sum(s.caught for s in r.students), r.hits)
            self.assertEqual(sum(s.phones for s in r.students), r.attempts)
            self.assertAlmostEqual(r.reward, r.hits - 0.05 * (r.attempts - r.hits))

    def test_population_audit(self):
        r = Room()
        i = r.prediction.target
        r.respond = lambda j, state: int(i != j)
        r.step()
        self.assertEqual(r.metrics()[4], 100)
        self.assertAlmostEqual(r.metrics()[9], 100 / 18)
        self.assertAlmostEqual(r.metrics()[3], 1700 / 18)

    def test_baseline(self):
        results = Study().evaluate(3)
        for row in results[:2]:
            self.assertEqual(row[4], row[5])
            self.assertAlmostEqual(row[8] + row[9], 100)


if __name__ == "__main__":
    unittest.main()

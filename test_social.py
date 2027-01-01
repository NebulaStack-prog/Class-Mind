import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from copy import deepcopy
from social import Plan, run_seed, episode, score, compare, schedule, SIZE, ROUNDS


class SocialTest(unittest.TestCase):
    def test_payoff(self):
        for partner in (0, 1):
            self.assertEqual(score(30, 0, partner) - score(30, 1, partner), 2)
        self.assertEqual(score(42, 0, 1), 50)
        self.assertEqual(score(42, 1, 1), 48)

    def test_matched_and_frozen(self):
        p = Plan(5, 1, 12, 4)
        r = run_seed(p, 5)
        self.assertEqual(r, run_seed(p, 5))
        before = deepcopy(r.tables)
        for t in range(p.tests):
            pairs, logs = r.replay(t)
            self.assertEqual(
                sorted(i for pair in pairs for i in pair), list(range(SIZE))
            )
            for a, b in pairs:
                for n in range(ROUNDS):
                    A, B = logs
                    self.assertEqual(A[n][a].state, (n, -1))
                    self.assertEqual(B[n][a].state, (n, B[n - 1][b].help if n else -1))

                    def base(row):
                        return row[a].score - score(0, row[a].help, row[b].help)

                    self.assertEqual(base(A[n]), base(B[n]))
        self.assertEqual(before, r.tables)
        self.assertIsNone(compare([r])[0][3])
        self.assertNotEqual(
            schedule(5, r.skills, 1, False), schedule(5, r.skills, 1, True)
        )

    def test_no_training(self):
        r = run_seed(Plan(train=0, tests=2), 5)
        self.assertTrue(all(a == b for a, b in r.trials))

    def test_returns(self):
        pairs, draws = schedule(8, [0.6] * SIZE, 0, False)
        for t in range(ROUNDS):
            for a, b in pairs:
                draws[t][a] = (25, 1, t % 2)
                draws[t][b] = (25, 1, 1 - t % 2)
        metrics, _ = episode(
            [{} for _ in range(SIZE)], [0.6] * SIZE, pairs, draws, True, False
        )
        self.assertEqual(metrics, (0, 50, 100, 29, 0, 81, 81, 0))

    def test_desktop(self):
        from studio import Studio, QApplication
        from PySide6.QtTest import QTest

        self.app = QApplication.instance() or QApplication([])
        w = Studio()
        self.addCleanup(w.close)
        w.tabs.setCurrentIndex(5)
        page = w.social
        for f, v in zip(page.fields, [5, 2, 4, 3]):
            f.setValue(v)
        page.launch()
        for _ in range(200):
            QTest.qWait(10)
            if not page.worker:
                break
        self.assertIsNone(page.worker)
        self.assertEqual(len(page.results), 2)
        page.series.setCurrentIndex(1)
        page.trial.setCurrentIndex(2)
        page.pair.setCurrentIndex(8)
        self.assertIn("·", page.log.item(9, 4).text())
        page.find_mutual()
        self.assertEqual(page.table.rowCount(), 7)

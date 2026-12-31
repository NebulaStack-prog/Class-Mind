import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
from pathlib import Path
import unittest
from studio import QApplication, Studio, heading, Plan, Worker, clock
from spatial_study import Study, export_csv, load_example
from spatial import Room, Policy


class Desktop2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Studio()
        self.w.training.timer.stop()
        self.addCleanup(self.w.close)

    def test_motion(self):
        self.assertEqual(heading(42), (0, -1))
        self.assertEqual(heading(12), (0, 1))
        self.assertEqual(heading(0), (-1, 0))
        self.assertEqual(heading(30), (1, 0))

    def test_pages(self):
        w = self.w
        self.assertEqual(w.tabs.count(), 6)
        for _ in range(60):
            w.classroom.single()
        w.tabs.setCurrentIndex(1)
        w.classroom.pick(7, 0)
        self.assertEqual(w.tabs.currentIndex(), 0)
        self.assertEqual(w.classroom.board.index, 7)
        self.assertEqual(
            w.classroom.history.rowCount(), len(w.classroom.room.students[7].answers)
        )
        self.assertEqual(w.classroom.status.text(), clock(180))
        w.mode.setCurrentIndex(1)
        self.assertEqual(w.classroom.room.policy.mode, "B")
        self.assertEqual(w.classroom.room.time, 0)
        for i in range(7):
            w.formulas.select(i)
        w.formulas.select(5)
        self.assertAlmostEqual(w.formulas.result, 0.41)

    def test_run_rewind_export(self):
        w = self.w
        worker = Worker(Plan(28, 2, 2, 2))
        worker.run()
        self.assertIsNone(worker.error)
        e = w.experiments
        e.plan, e.records, e.memories = worker.plan, worker.records, worker.memories
        for i in range(3):
            e.scenarios.button(i).click()
            e.refresh()
            e.show_replay()
            r = e.replay
            r.position.setValue(124)
            r.position.setValue(32)
            actual = r.rooms[1]
            expected = Room(worker.memories[0], 28, 1)
            for _ in range(32):
                expected.step()
            self.assertEqual(actual.metrics(), expected.metrics())
            r.close()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "data.csv"
            export_csv(path, e.records, 2, 0.05)
            self.assertEqual(load_example(path, e.plan), e.records)

    def test_checkpoint_axis_and_resume(self):
        t = self.w.training
        for count, expected in [(49, [0, 49]), (2, [0, 49, 50, 51])]:
            t.episodes.setValue(count)
            t.begin()
            for _ in range(2000):
                if not t.timer.isActive():
                    break
                t.advance()
            self.assertFalse(t.timer.isActive())
            self.assertEqual(t.chart.episodes, expected)
            self.assertEqual(len(set(t.lines[0])), 1)
            for i, line in enumerate(t.lines):
                self.assertEqual(len(line), len(expected))
                self.assertEqual(line[-1], t.rows[i][:3])
        t.compare.click()
        self.assertEqual(t.chart.lines[-1], tuple(row[10] for row in t.rows))
        self.assertEqual(len(set(row[0] for row in t.chart.lines)), 1)
        t.new()
        self.assertEqual(t.chart.lines, [])
        self.assertEqual(t.chart.episodes, [])
        self.assertFalse(any(t.lines))

    def test_training_matches_alpha(self):
        study = Study()
        for _ in range(3):
            list(study.train_cycle())
        for i, m in [(3, "D"), (1, "B")]:
            p = Policy(m)
            for j in range(3):
                Room(p, 28, j, True).run()
            self.assertEqual(study.rooms[i], p)
            self.assertEqual(study.demo(i).run(), Room(p).run())

    def test_training_modes_and_settings(self):
        w = self.w
        w.resize(960, 600)
        w.show()
        t = w.training
        for index in range(w.tabs.count()):
            w.tabs.setCurrentIndex(index)
            self.app.processEvents()
            self.assertEqual(w.mode.isVisible(), index == 0)
        w.tabs.setCurrentIndex(2)
        t.options.click()
        self.app.processEvents()
        self.assertEqual(w.mode.count(), 4)
        self.assertEqual(t.table.rowCount(), 4)
        self.assertTrue(all(not t.table.isRowHidden(i) for i in range(4)))
        self.assertIsNone(t.variant)
        self.assertFalse(hasattr(t, "more"))
        self.assertEqual(t.research_btn.text(), "Web версия")
        self.assertEqual(t.table.horizontalScrollBar().maximum(), 0)
        self.assertEqual(w.tabs.currentWidget().verticalScrollBar().maximum(), 0)
        t.seed.setValue(29)
        t.reset_btn.click()
        t.timer.stop()
        self.assertEqual(t.study.seed, 29)
        self.assertEqual(t.study.variant, 3)
        self.assertEqual([p.mode for p in t.study.rooms], list("ABCD"))
        t.pick(1, 0)
        self.assertEqual(w.classroom.room.policy.mode, "B")
        self.assertTrue(t.window.text().startswith("B"))
        list(t.study.train_cycle())
        self.assertEqual([p.episodes for p in t.study.rooms], [0, 1, 1, 1])
        self.assertEqual([bool(p.teacher) for p in t.study.rooms], [False,False,True,True])
        self.assertEqual([any(p.tables) for p in t.study.rooms], [False,True,False,True])
        self.assertEqual(set(w.experiments.records[0][1][0]), {"D","B","fixed_on_D"})

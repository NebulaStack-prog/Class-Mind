"""Exercise the native research flow offscreen, with real model updates."""

import os
import tempfile
import time
import unittest
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(find_spec("PySide6"), "PySide6 not installed")
class ResearchDesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from main import App, QApplication

        cls.app = QApplication.instance() or QApplication([])
        cls.w = App()
        cls.w.resize(1280, 720)
        cls.w.show()
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def wait(self):
        deadline = time.monotonic() + 40
        while self.w.experiments.worker and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertIsNone(self.w.experiments.worker)

    def test_formula_examples(self):
        from PySide6.QtCore import Qt

        from model import TEACHER_ALPHA, TEACHER_GAMMA
        from research import discounted_return

        w = self.w
        original = deepcopy(w.classroom.room.memory)
        w.group.button(4).click()
        f = w.formulas
        for i in range(7):
            f.topics.button(i).click()
            self.app.processEvents()
            self.assertTrue(f.equation.text())
            self.assertTrue(
                f.equation.textInteractionFlags()
                & Qt.TextInteractionFlag.TextSelectableByMouse
            )
            f.more.click()
            self.assertTrue(f.more.isChecked())
            f.more.click()
            self.assertTrue(f.equation.accessibleName())
            self.assertTrue(f.answer.text())
            if i == 0:
                self.assertAlmostEqual(f.result, 0.652)
                f.fields["agent"].setCurrentIndex(1)
                f.fields["reward"].setValue(-0.15)
                self.assertAlmostEqual(
                    f.result, 0.4 + TEACHER_ALPHA * (-0.15 + TEACHER_GAMMA * 0.8 - 0.4)
                )
                f.fields["end"].setCurrentIndex(1)
                self.assertFalse(f.fields["next"].isEnabled())
                self.assertAlmostEqual(f.result, 0.4 + TEACHER_ALPHA * (-0.15 - 0.4))
            elif i == 1:
                self.assertAlmostEqual(f.result, 0.85)
                f.fields["hit"].setCurrentIndex(1)
                f.fields["phones"].setValue(18)
                self.assertAlmostEqual(f.result, -0.85)
            elif i == 2:
                self.assertEqual(f.result, -18)
                f.fields["event"].setCurrentIndex(1)
                self.assertEqual(f.result, 0)
            elif i == 3:
                f.fields["checks"].setValue(0)
                self.assertEqual(f.fields["hits"].value(), 0)
                self.assertAlmostEqual(f.result, 0.5)
            elif i == 4:
                f.fields["episode"].setValue(500)
                self.assertAlmostEqual(f.result, 0.05)
                f.fields["phase"].setCurrentIndex(1)
                self.assertEqual(f.result, 0)
            elif i == 5:
                f.fields["skill"].setCurrentIndex(2)
                f.fields["noise"].setValue(0.12)
                self.assertEqual(f.result, 1)
            else:
                self.assertAlmostEqual(f.result, discounted_return([1, -0.1, 0.85]))
            f.reset.click()
            self.assertFalse(f.more.isChecked())
        self.assertEqual(w.classroom.room.memory, original)

    def test_sample_numbers(self):
        from experiments import ARCHIVE, archive_records, compare

        records = archive_records()
        self.assertEqual(len(records), 30)
        for i, reward in [(1, 3.61675), (2, 0.046)]:
            data = compare(records, ARCHIVE.episodes, i)
            self.assertAlmostEqual(data["reward"][2], reward, places=3)
            self.assertAlmostEqual(
                data["reward"][2], data["hits"][2] - 0.05 * data["missed"][2]
            )
        self.assertAlmostEqual(
            compare(records, 300, 0)["phone_pct"][2], -33.77, places=2
        )

    def test_custom_run_replay_and_csv(self):
        from analysis import read
        from experiments import Plan
        from model import EVAL, Room
        from research import checkpoints

        w = self.w
        demo = w.classroom.room
        w.group.button(3).click()
        e = w.experiments
        plan = Plan(2030, 2, 3, 2)
        e.configure(plan)
        e.launch.click()
        self.assertFalse(e.export.isEnabled())
        self.wait()
        self.assertEqual(e.plan, plan)
        self.assertEqual(e.origin, "Расчёт")
        self.assertEqual(
            e.records, [(s, checkpoints(s, (0, 3), 2)) for s in (2030, 2031)]
        )
        self.assertIs(demo, w.classroom.room)
        with tempfile.TemporaryDirectory() as output:
            path = Path(output) / "серии.csv"
            with patch(
                "experiments.QFileDialog.getSaveFileName", return_value=(str(path), "")
            ):
                e.export.click()
            parsed = read(path)
            for s, record in e.records:
                for k, values in record.items():
                    self.assertEqual(parsed[k, 2, 0.05][s], values)
        memories = deepcopy(e.memories)
        for i in range(3):
            e.scenarios.button(i).click()
            e.watch.click()
            r = e.replay
            self.assertTrue(r.isVisible())
            left, right = r.rooms
            if i == 2:
                self.assertIs(left.memory, right.memory)
            r.step.click()
            self.assertEqual(left.time, 1)
            r.position.setValue(100)
            self.assertTrue(left.done and right.done)
            if i == 0:
                self.assertEqual(left.metrics(), Room(3, 2030).run(EVAL))
            if i == 2:
                self.assertEqual(left.used[0], left.time)
            saved = right.metrics()
            r.position.setValue(3)
            self.assertEqual((left.time, right.time), (3, 3))
            r.position.setValue(100)
            self.assertEqual(saved, right.metrics())
            r.close()
        self.assertEqual(memories, e.memories)
        e.restore.click()
        self.assertEqual(e.origin, "Пример")
        e.restore.click()
        self.assertEqual(e.plan, plan)
        self.assertEqual(e.memories, memories)

    def test_cancel_keeps_previous_results(self):
        from experiments import Plan

        self.w.group.button(3).click()
        e = self.w.experiments
        previous = e.records
        e.configure(Plan(3000, 2, 300, 2))
        e.launch.click()
        e.launch.click()
        self.wait()
        self.assertTrue(e.launch.isEnabled())
        self.assertIs(e.records, previous)
        self.assertTrue(e.watch.isEnabled())

    def test_room_estimates_and_shortcuts(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        w = self.w
        w.group.button(0).click()
        w.classroom.replay.click()
        w.classroom.student.setCurrentIndex(0)
        self.assertIn("0,00", w.classroom.q_values.text())
        w.activateWindow()
        self.app.processEvents()
        QTest.keyClick(w, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.classroom.room.time, 1)
        w.group.button(4).click()
        QTest.keyClick(w, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.classroom.room.time, 1)

    def test_archive_table_and_replay(self):
        from experiments import ARCHIVE, Plan
        from model import Room
        from research import evaluate

        w = self.w
        w.group.button(3).click()
        e = w.experiments
        e.restore_archive()
        e.presets.button(1).click()
        self.assertEqual(e.selected(), ARCHIVE)
        e.presets.button(0).click()
        self.assertEqual(e.selected(), Plan())
        for i, amount in enumerate(("−8,698", "+3,617", "+0,046")):
            e.scenarios.button(i).click()
            self.assertEqual(e.table.item(5, 3).text(), amount)
            self.assertTrue(e.table.item(0, 3).text().endswith(" п. п."))
            self.assertTrue(e.table.item(0, 1).text().endswith(" %"))
            self.assertTrue(e.table.item(0, 0).toolTip())
        e.watch.click()
        self.wait()
        r = e.replay
        self.assertIsNotNone(r)
        self.assertIs(r.rooms[0].memory, r.rooms[1].memory)
        r.play.click()
        self.assertTrue(r.clock.isActive())
        r.play.click()
        self.assertFalse(r.clock.isActive())
        r.step.click()
        r.restart.click()
        self.assertEqual([room.time for room in r.rooms], [0, 0])
        r.close_btn.click()
        self.assertFalse(r.isVisible())
        # Reconstruct the two frozen test populations for the first archived seed.
        for mode, name in [(3, "D"), (4, "fixed_on_D")]:
            stats = evaluate(Room(mode, ARCHIVE.seed, e.memories[0]), ARCHIVE.tests)
            self.assertEqual(stats, tuple(e.records[0][1][300][name].values()))

    def test_display_matches_all_archive_metrics(self):
        import csv
        from statistics import mean

        from analysis import ROOT
        from experiments import METRICS

        with (ROOT / "data/holdout.csv").open(encoding="utf-8-sig") as file:
            data = list(csv.DictReader(file, delimiter=";"))

        def group(policy, step, metric):
            return {
                r["seed"]: float(r[metric])
                for r in data
                if r["policy"] == policy and r["train"] == step
            }

        e = self.w.experiments
        e.restore_archive()
        for i, (policy, step) in enumerate(
            [("D", "0"), ("E", "300"), ("fixed_on_D", "300")]
        ):
            e.scenarios.button(i).click()
            for row, (metric, *_) in enumerate(METRICS):
                lhs, rhs = group(policy, step, metric), group("D", "300", metric)
                expected = [
                    mean(lhs.values()),
                    mean(rhs.values()),
                    mean(rhs[s] - lhs[s] for s in lhs),
                ]
                for col, value in enumerate(expected, 1):
                    raw = e.table.item(row, col).text().split()[0]
                    self.assertAlmostEqual(
                        float(raw.replace("−", "-").replace(",", ".")),
                        value,
                        delta=0.0005000001,
                    )

    def test_sizes_and_keyboard(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        w = self.w
        w.activateWindow()
        self.app.processEvents()
        for width, height in (
            (1366, 768),
            (1920, 1080),
            (1280, 720),
            (1024, 768),
            (683, 512),
        ):
            w.resize(width, height)
            for i in range(5):
                if width == 1366:
                    QTest.keyClick(w, Qt.Key.Key_1 + i, Qt.KeyboardModifier.AltModifier)
                    QTest.qWait(120)
                else:
                    w.group.button(i).click()
                for _ in range(3):
                    self.app.processEvents()
                self.assertEqual(w.tabs.currentIndex(), i)
                self.assertEqual(w.width(), width)
                self.assertEqual(
                    w.tabs.currentWidget().horizontalScrollBar().maximum(), 0
                )
                if width >= 1024 and i == 2:
                    self.assertEqual(
                        w.training.table.horizontalScrollBar().maximum(), 0
                    )
        w.resize(1280, 720)

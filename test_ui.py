"""Desktop smoke tests. The simulator tests also run without Qt."""

import os
import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("PySide6"), "PySide6 not installed")
class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from main import App, QApplication

        cls.app = QApplication.instance() or QApplication([])
        cls.w = App()
        cls.w.show()

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_training_and_modes(self):
        w = self.w
        w.group.button(2).click()
        t = w.training
        self.assertTrue(t.table.isRowHidden(0))
        t.options.click()
        t.more.click()
        self.assertFalse(t.table.isRowHidden(0))
        t.seed.setValue(42)
        self.assertFalse(t.train.isEnabled())
        t.reset_btn.click()
        t.episodes.setValue(6)
        t.train.click()
        for _ in range(10):
            t.advance()
        self.assertEqual(len(t.chart.lines), 2)
        t.train.click()
        t.advance()
        self.assertEqual(t.study.episodes, 2)
        w.mode.setCurrentIndex(0)
        t.more.click()
        self.assertEqual(w.classroom.room.mode, 3)
        t.options.click()
        t.episodes.setValue(1)
        t.train.click()
        while t.timer.isActive():
            t.advance()
        self.assertEqual(t.study.episodes, 3)
        self.assertEqual(t.rows, t.study.evaluate(20))

    def test_navigation(self):
        w = self.w
        c = w.classroom
        w.group.button(0).click()
        c.replay.click()
        c.step.click()
        self.assertEqual(c.room.time, 1)
        c.play.click()
        self.assertTrue(c.timer.isActive())
        w.group.button(1).click()
        self.assertFalse(c.timer.isActive())
        c.people.cellClicked.emit(5, 1)
        self.assertEqual(c.student.currentIndex(), 5)
        self.assertEqual(c.history.rowCount(), 1)
        self.assertEqual(w.tabs.currentIndex(), 0)

    def test_browser_lab_is_independent(self):
        from unittest.mock import patch
        from urllib.request import urlopen

        with patch("main.webbrowser.open", return_value=True) as launch:
            original = self.w.training.study
            self.w.training.research_btn.click()
            url = self.w.lab_server.url
            launch.assert_called_once_with(url)
            with urlopen(url, timeout=5) as response:
                self.assertIn(b'"live": true', response.read())
            self.w.training.research_btn.click()
            self.assertEqual(self.w.lab_server.url, url)
            self.assertIs(self.w.training.study, original)

    def test_playback_restart_and_disclosures(self):
        w = self.w
        c = w.classroom
        w.group.button(0).click()
        c.replay.click()
        for i, ms in enumerate((1500, 750, 300, 75)):
            c.speed.setCurrentIndex(i)
            self.assertEqual(c.timer.interval(), ms)
        c.play.click()
        c.tick()
        c.play.click()
        self.assertFalse(c.timer.isActive())
        c.play.click()
        self.assertTrue(c.timer.isActive())
        c.step.click()
        self.assertFalse(c.timer.isActive())
        self.assertEqual(c.room.time, 2)
        for button, detail in [
            (c.teacher_button, c.teacher_detail),
            (c.pupil_button, c.q_values),
        ]:
            button.click()
            self.assertTrue(detail.isVisible())
            button.click()
            self.assertTrue(detail.isHidden())
        first = c.room.history.copy()
        c.replay.click()
        self.assertEqual(c.room.time, 0)
        c.step.click()
        c.step.click()
        self.assertEqual(c.room.history, first)

    def test_complete_cycle_on_interruption(self):
        from model import Study

        w = self.w
        t = w.training
        w.group.button(2).click()
        t.reset_btn.click()
        t.episodes.setValue(20)
        t.train.click()
        t.advance()
        t.train.click()
        while t.running:
            t.advance()
        reference = Study(t.study.seed, t.study.variant)
        reference.train(1)
        self.assertEqual(t.study.curves, reference.curves)
        self.assertEqual(t.study.episodes, 1)
        self.assertTrue(w.mode.isEnabled())
        self.assertTrue(w.group.button(0).isEnabled())

    def test_stable_playback_layout(self):
        from model import Room
        from replay import Replay

        w = self.w
        c = w.classroom
        w.resize(1024, 680)
        w.group.button(0).click()
        c.reset()
        for _ in range(4):
            self.app.processEvents()
        before = c.board.geometry()
        for step in range(100):
            if step in (5, 19):
                c.teacher_button.click()
                c.pupil_button.click()
            c.single()
            self.app.processEvents()
            self.assertEqual(before, c.board.geometry())
        pair = Replay(w, [Room(3), Room(4)], ["Первый", "Второй"], 0)
        pair.resize(1060, 620)
        pair.show()
        try:
            for _ in range(3):
                self.app.processEvents()
            bounds = [v[0].geometry() for v in pair.views]
            for i in range(1, 101):
                pair.position.setValue(i)
                self.app.processEvents()
                self.assertEqual(bounds, [v[0].geometry() for v in pair.views])
        finally:
            pair.close()
            c.reset()

    def test_dropdown_and_numeric_geometry(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QAbstractSpinBox

        w = self.w
        w.group.button(0).click()
        for field in [w.mode, w.classroom.speed, w.classroom.student]:
            field.showPopup()
            self.app.processEvents()
            view = field.view()
            popup = view.window()
            self.assertTrue(popup.isVisible())
            self.assertFalse(popup.mask().contains(QPoint(0, 0)))
            self.assertTrue(popup.mask().contains(popup.rect().center()))
            self.assertLessEqual(popup.height(), 330)
            QTest.keyClick(view, Qt.Key.Key_Escape)
            field.hidePopup()
        w.group.button(4).click()
        w.resize(1366, 768)
        for i in range(7):
            w.formulas.select(i)
            self.app.processEvents()
            for field in w.formulas.fields.values():
                self.assertLessEqual(
                    field.width(), 150 if isinstance(field, QAbstractSpinBox) else 240
                )
        w.formulas.select(0)
        w.group.button(0).click()

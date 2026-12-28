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
        w.group.button(1).click()
        self.assertTrue(w.table.isRowHidden(0))
        w.options.click()
        w.more.click()
        self.assertFalse(w.table.isRowHidden(0))
        w.seed.setValue(42)
        self.assertFalse(w.train.isEnabled())
        w.reset_btn.click()
        w.episodes.setValue(6)
        w.train.click()
        w.train_batch()
        self.assertEqual(len(w.chart.lines), 2)
        w.train.click()
        self.assertEqual(w.study.episodes, 2)
        w.mode.setCurrentIndex(0)
        w.more.click()
        self.assertEqual(w.room.mode, 3)
        w.options.click()

    def test_navigation(self):
        w = self.w
        w.group.button(0).click()
        w.replay.click()
        w.step.click()
        self.assertEqual(w.room.time, 1)
        w.play.click()
        self.assertTrue(w.timer.isActive())
        w.group.button(2).click()
        self.assertFalse(w.timer.isActive())
        w.people.cellClicked.emit(5, 1)
        self.assertEqual(w.student.currentIndex(), 5)
        self.assertEqual(w.history.rowCount(), 1)
        self.assertEqual(w.tabs.currentIndex(), 0)

    def test_browser_lab_is_independent(self):
        from unittest.mock import patch
        from urllib.request import urlopen

        with patch("main.webbrowser.open", return_value=True) as launch:
            original = self.w.study
            self.w.research_btn.click()
            url = self.w.lab_server.url
            launch.assert_called_once_with(url)
            with urlopen(url, timeout=5) as response:
                self.assertIn(b'"live": true', response.read())
            self.w.research_btn.click()
            self.assertEqual(self.w.lab_server.url, url)
            self.assertIs(self.w.study, original)

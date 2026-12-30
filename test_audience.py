import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton
from studio import Studio


class AudienceLayout(unittest.TestCase):
    def test_sidebar_fits_and_updates(self):
        app = QApplication.instance() or QApplication([])
        window = Studio()
        self.addCleanup(window.close)
        window.training.timer.stop()
        window.show()
        room = window.classroom
        room.student.setCurrentIndex(7)
        for size in [(1366, 700), (1024, 560), (900, 540), (1210, 750)]:
            window.resize(*size)
            for _ in range(60):
                room.single()
            app.processEvents()
            self.assertEqual(room.side.verticalScrollBar().maximum(), 0)
            self.assertEqual(window.tabs.widget(0).verticalScrollBar().maximum(), 0)
            self.assertFalse(room.side.findChildren(QPushButton))
            self.assertTrue(room.observation.isVisible())
            self.assertTrue(all(v.isVisible() for v in room.teacher_stats + room.pupil_stats))
            self.assertEqual(room.teacher_stats[0].text(), str(sum(room.room.checks)))
            self.assertEqual(room.pupil_stats[0].text(), str(room.room.checks[7]))
            self.assertEqual(room.history.rowCount(), len(room.room.students[7].answers))
        self.assertGreater(room.history.verticalScrollBar().maximum(), 0)

"""Rendering regressions for turns in the spatial classroom."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication
import view
from studio import Board, Room, Policy


class Portraits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_profiles_are_mirrored_and_hair_is_behind(self):
        def portrait(side):
            frame = QImage(32, 32, QImage.Format.Format_ARGB32)
            frame.fill(0)
            with QPainter(frame) as painter:
                view.head(painter, 16, 16, 7, side=side)
            return frame

        left, right = portrait(-1), portrait(1)
        for y in range(32):
            for x in range(32):
                self.assertEqual(left.pixel(x, y), right.pixel(31 - x, y))
        self.assertTrue(right.pixelColor(7, 16).alpha())
        self.assertFalse(right.pixelColor(24, 16).alpha())

    def test_one_head_per_seated_student_and_one_teacher(self):
        board = Board()
        board.room = Room(Policy("D"))
        for student in board.room.students:
            student.phase = "Смотрит"
        original = view.head
        with patch("view.head", wraps=original) as pupils, patch(
            "studio.head", wraps=original
        ) as teacher:
            board.grab()
            self.assertEqual(pupils.call_count, 18)
            self.assertEqual(teacher.call_count, 1)

    def test_equal_eyes_at_fractional_zoom(self):
        for zoom in (1.3, 1.56, 1.78, 1.9, 2.1, 2.45, 2.76):
            for shift in (0.0, 0.3, 0.8):
                frame = QImage(80, 80, QImage.Format.Format_ARGB32)
                frame.fill(0)
                with QPainter(frame) as painter:
                    painter.translate(40 + shift, 40 + shift)
                    painter.scale(zoom, zoom)
                    view.head(painter, 0, 0, 7, True)
                center = round(40 + shift)
                y = center + round(3 * zoom)
                for distance in range(round(4 * zoom)):
                    left = frame.pixelColor(center - distance - 1, y)
                    right = frame.pixelColor(center + distance, y)
                    self.assertEqual(left, right, (zoom, shift, distance))
                eye = frame.pixelColor(center + round(2.5 * zoom - .5), y)
                self.assertEqual(eye.name(), view.EDGE)

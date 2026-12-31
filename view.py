"""Vector classroom and training curve. No external images or fonts."""

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget, QToolTip

from model import DIFFICULTY

MINT = "#61e1c0"
GOLD = "#ffb56a"
BLUE = "#8ab7ff"
RED = "#ff808b"
INK = "#e7f2fe"
FAINT = "#a8b3cf"
CENTER = Qt.AlignmentFlag.AlignCenter


def rect(p, x, y, w, h, fill, r=6, stroke=None):
    p.setBrush(QColor(fill))
    p.setPen(QPen(QColor(stroke), 1.6) if stroke else Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def text(p, x, y, w, h, caption, color=INK, size=12, bold=False):
    f = QFont()
    f.setBold(bold)
    f.setPixelSize(size)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(x, y, w, h), CENTER, str(caption))


DESKS = [(94 + 106 * (j % 3), 94 + 77 * (j // 3)) for j in range(9)]
SEATS = [(x + d, y) for x, y in DESKS for d in (-20, 20)]

EDGE = "#241f25"


def box(p, x, y, w, h, c):
    p.fillRect(round(x), round(y), w, h, QColor(c))


def panel(p, x, y, w, h, c, edge=EDGE):
    box(p, x, y, w, h, edge)
    box(p, x + 1, y + 1, w - 2, h - 2, c)


def poly(p, pts, c):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(c))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def plant(p, x, y):
    panel(p, x - 5, y, 11, 8, "#9d5b44")
    panel(p, x - 6, y, 13, 3, "#ca8561")
    for a, b, c in [
        (-6, -3, "#526144"),
        (5, -5, "#5a7043"),
        (0, -10, "#70844d"),
        (-4, -7, "#97a755"),
        (1, -4, "#60763c"),
    ]:
        box(p, x + a - 3, y + b, 8, 5, "#3d4732")
        box(p, x + a - 2, y + b - 2, 6, 6, c)
        box(p, x + a - 1, y + b - 2, 3, 2, "#b2b960")


def scenery():
    bg = QPixmap(400, 300)
    bg.fill(QColor("#302c32"))
    rng = random.Random(44)
    with QPainter(bg) as p:
        panel(p, 4, 4, 392, 292, "#ccbaa6")
        box(p, 23, 31, 354, 264, "#918273")
        p.save()
        p.setClipRect(QRectF(23, 31, 354, 264))
        for y in range(32, 295, 11):
            for x in range(23 - rng.randrange(50), 377, 52):
                box(
                    p,
                    x,
                    y,
                    51,
                    10,
                    rng.choice(["#a99a88", "#aa9986", "#a69483", "#ad9c89"]),
                )
                box(p, x + 3, y + 1, 36, 1, "#18ffefd3")
        p.restore()
        for x in [5, 377]:
            box(p, x, 5, 18, 290, "#c9b9a7")
            box(p, x + 17 if x == 5 else x, 5, 1, 290, "#50443f")
        box(p, 23, 5, 354, 25, "#dbcbb8")
        box(p, 23, 6, 354, 2, "#eee0ca")
        box(p, 23, 30, 354, 3, "#79695e")
        box(p, 23, 33, 354, 3, "#27000000")
        for y in range(42, 268, 58):
            poly(p, [(23, y), (66, y + 49), (66, y + 90), (23, y + 41)], "#37fff2c7")
            poly(p, [(6, y - 5), (21, y + 6), (21, y + 49), (6, y + 38)], EDGE)
            poly(p, [(8, y - 1), (19, y + 7), (19, y + 45), (8, y + 37)], "#b5d4e4")
            for z in (0, 20):
                poly(
                    p,
                    [(8, y + z), (19, y + z + 8), (19, y + z + 10), (8, y + z + 2)],
                    "#eff4f4",
                )
        box(p, 5, 295, 390, 5, "#302c32")
        panel(p, 377, 121, 18, 55, "#61493d")
        panel(p, 379, 124, 14, 48, "#92664b")
        box(p, 381, 148, 3, 3, "#f8cb79")
        panel(p, 132, 7, 136, 26, "#916e4b")
        panel(p, 134, 9, 132, 22, "#23443b")
        box(p, 133, 31, 134, 2, "#b0895c")
        box(p, 239, 30, 6, 1, "#eef1ce")
        panel(p, 61, 23, 16, 12, "#393336")
        panel(p, 42, 30, 56, 16, "#684635")
        panel(p, 41, 28, 58, 14, "#a57450")
        box(p, 43, 29, 54, 1, "#c3976f")
        box(p, 83, 30, 8, 9, "#f2e0bd")
        for y in [32, 34, 36]:
            box(p, 84, y, 5, 1, "#ad9e8c")
        panel(p, 314, 11, 32, 31, "#644735")
        for y in [14, 26]:
            box(p, 316, y, 28, 10, "#3e3130")
            for x in range(317, 342, 4):
                h = rng.randrange(5, 10)
                box(
                    p,
                    x,
                    y + 10 - h,
                    3,
                    h,
                    rng.choice(["#7c9580", "#9e7055", "#617287", "#c0a472"]),
                )
        plant(p, 364, 34)
        plant(p, 30, 34)
        panel(p, 281, 12, 13, 13, "#fff1d2")
        box(p, 287, 14, 1, 5, EDGE)
        box(p, 287, 18, 4, 1, EDGE)
    return bg


# Portraits share a centre and use the same palette as the rear view.
_FRONT = (
    "....######....",
    "..##hhhhhh##..",
    ".#hhllllhhhh#.",
    ".#hllhhhhhhh#.",
    "#hhhhhhhhhhhh#",
    "#hhhsshhsshhh#",
    "#hhsssssssshh#",
    "#hssssssssssh#",
    "#hssssssssssh#",
    "#hssssssssssh#",
    ".#ssssssssss#.",
    "..#sssmmsss#..",
    "...#ssssss#...",
    "....######....",
)
_PROFILE = (
    "....######....",
    "..##hhhhhh##..",
    ".#hhllllhhhh#.",
    ".#hllhhhhhhh#.",
    "#hhhhhhhhhhhh#",
    "#hhhhhhhsshhh#",
    "#hhhhhhssssss#",
    "#hhhhhhsssss#.",
    "#hhhsshsss#s#.",
    "#hhhssshss#s#.",
    ".#hhhsssssss#.",
    "..#hhhsssmss#.",
    "...###sssss#..",
    "......#####...",
)


def head(p, x, y, i, front=False, *, side=0):
    base, shine = [
        ("#422a28", "#654034"),
        ("#382b32", "#50404a"),
        ("#804e35", "#aa7049"),
        ("#25212a", "#393442"),
        ("#c78e52", "#ebbb79"),
        ("#51382c", "#73503b"),
        ("#663732", "#915145"),
    ][i % 7]
    skin = ("#edb584", "#ba7857", "#edc497", "#d89668")[i % 4]
    if side or front:
        p.save()
        p.translate(x, y)
        # Anchor the portrait to the physical pixel grid, including display scaling.
        transform = p.deviceTransform()
        sx, sy = transform.m11(), transform.m22()
        p.translate(
            (round(transform.dx()) - transform.dx()) / sx,
            (round(transform.dy()) - transform.dy()) / sy,
        )
        if side < 0:
            p.scale(-1, 1)
        if side and i % 3 == 1:
            # Hair is behind the skull, on the side opposite the nose.
            panel(p, -10, -2, 6, 6, base)
            box(p, -9, -1, 2, 1, shine)
        elif i % 3 == 2:
            for offset in ((-7,) if side else (-7, 4)):
                panel(p, offset, 2, 4, 6, base)
        palette = {"#": EDGE, "s": skin, "m": "#803e38", "h": base, "l": shine}
        for row, pixels in enumerate(_PROFILE if side else _FRONT):
            for col, key in enumerate(pixels):
                if key != ".":
                    box(p, col - 7, row - 6, 1, 1, palette[key])
        if not side:
            # Round once for both eyes. Independent rounding makes one eye narrower.
            width = max(1, round(sx))
            offset = max(1, round(2.5 * sx - width / 2))
            top, height = round(2 * sy), max(1, round(2 * sy))
            for left in (-offset - width, offset):
                p.fillRect(
                    QRectF(left / sx, top / sy, width / sx, height / sy), QColor(EDGE)
                )
        p.restore()
        return
    for dx, dy, w, h, c in [
        (-5, -6, 10, 14, EDGE),
        (-7, -4, 14, 10, EDGE),
        (-6, -5, 12, 12, EDGE),
        (-5, -5, 10, 11, base),
        (-6, -3, 12, 8, base),
        (-4, -4, 8, 2, shine),
        (-5, -2, 3, 2, shine),
    ]:
        box(p, x + dx, y + dy, w, h, c)
    if i % 3 == 1:
        panel(p, x - 3, y + 2, 7, 7, base)
        box(p, x - 1, y + 3, 3, 1, shine)
    elif i % 3 == 2:
        for k in (-7, 4):
            box(p, x + k, y + 3, 3, 5, base)


def pupil(p, x, y, i, s, t, selected, confidence, *, look=None):
    p.save()
    p.translate(x, y)
    active = s.status == "Пишет"
    color = (
        RED
        if s.status == "Удалён"
        else (
            (BLUE, GOLD, MINT)[s.action] if s.action >= 0 else FAINT if active else MINT
        )
    )
    box(p, -16, -6, 35, 20, "#420f121a")
    if selected:
        for a in (-1, 1):
            for b in (-1, 1):
                box(p, 18 * a - 2, 2 + 14 * b, 6, 2, "#fff6d8")
                box(p, 18 * a, 2 + 14 * b - (4 if b == 1 else 0), 2, 6, "#fff6d8")
    box(p, -15, -7, 30, 2, color)
    if s.status == "Удалён":
        for z in range(-5, 6):
            for d in (-1, 1):
                box(p, z - 2, d * z - 3, 4, 4, EDGE)
        for z in range(-5, 6):
            for d in (-1, 1):
                box(p, z - 1, d * z - 2, 2, 2, RED)
    else:
        phase = t * (2.5 + i % 4 * 0.45) + i * 2.7
        reading = (
            active
            and confidence is not None
            and (t % 1) < (0.15 + 0.40 * (1 - confidence))
        )
        move = round(math.sin(phase)) if active and not reading else 0
        box(p, -12, -4, 8, 7, "#fff2d6")
        for k in (-3, -1, 1):
            box(p, -11, k, 5, 1, "#ac9f85")
        coat = ["#4e5565", "#dfd2be", "#625359", "#405268", "#b1a597"][i % 5]
        panel(p, -8, 3, 16, 11, coat)
        box(p, -10, move, 3, 4, "#f4bd8c")
        if s.action == 1:
            panel(p, 6, -5 + move, 8, 11, EDGE)
            box(p, 7, -4 + move, 6, 8, GOLD)
            box(p, 8, -3 + move, 4, 2, "#fff4c9")
            box(p, 10, 4 + move, 3, 3, "#f2bd8c")
        else:
            box(p, -11, -4 + move, 2, 5, "#384966")
        if look is not None:
            dx, dy = look
            side = (1 if dx > 0 else -1) if abs(dx) > abs(dy) else 0
            head(p, side, -3, i, dy > 0, side=side)
        else:
            head(
                p,
                -2 if reading else move if s.action == 1 else 0,
                move - 1 if reading else move,
                i,
            )
        if reading and confidence < 0.60:
            for z in range(3):
                box(p, -9 + z * 3, -12 - (int(phase + z) % 2), 2, 2, "#fff5cf")
        panel(p, -7, 9, 14, 6, "#4c4547")
        box(p, -6, 10, 12, 1, "#776766")
        box(p, -6, 12, round(12 * s.answered / 100), 2, color)
        if s.warned:
            panel(p, 10, -15, 7, 11, EDGE)
            box(p, 13, -13, 2, 4, GOLD)
            box(p, 13, -8, 2, 2, GOLD)
    p.restore()


class Classroom(QWidget):
    picked = Signal(int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 340)
        self.bg = scenery()
        self.room = None
        self.index = 0
        self.targets = []
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.update)
        self.start = 0
        self.running = False
        self.setAccessibleName("Класс. Выберите парту или ученика в списке справа.")

    def sync(self, running, interval):
        self.start = time.monotonic()
        self.interval = max(1, interval)
        self.running = running
        if running:
            self.clock.start(33)
        else:
            self.clock.stop()
        self.update()

    def mousePressEvent(self, e):
        for i, area in enumerate(self.targets):
            if area.contains(e.position()):
                self.picked.emit(i)
                break

    def paintEvent(self, e):
        r = self.room
        if not r:
            return
        f = (
            min(1, (time.monotonic() - self.start) * 1000 / self.interval)
            if self.running
            else 0
        )
        t = r.time + f
        k = min(self.width() / 400, self.height() / 300)
        ox, oy = (self.width() - 400 * k) / 2, (self.height() - 300 * k) / 2
        pred = r.prediction
        target = pred.target if pred else -1
        with QPainter(self) as p:
            p.translate(ox, oy)
            p.scale(k, k)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, 400, 300), 9, 9)
            p.setClipPath(clip)
            p.drawPixmap(0, 0, self.bg)
            text(
                p,
                134,
                8,
                132,
                22,
                (
                    f"{DIFFICULTY[r.difficulty] if r.difficulty is not None else 'Вопрос'}   {r.time + 1} / 100"
                    if pred
                    else "Тест завершён"
                ),
                "#f9f1d8",
                9,
                True,
            )
            x, y = 200, 58
            if pred:
                u, v = SEATS[target]
                x = 200 + (u - 200) * 0.42
                if r.history and self.running:
                    old = 200 + (SEATS[r.history[-1][0].target][0] - 200) * 0.42
                    x = old + (x - old) * min(1, f * 3)
                poly(
                    p,
                    [(x - 3, y), (x + 3, y), (u + 19, v + 9), (u - 19, v + 9)],
                    "#66fff6a3",
                )
                p.setPen(QPen(QColor("#ffefa4"), 1))
                for d in (-1, 1):
                    p.drawLine(QPointF(x + d * 3, y), QPointF(u + d * 19, v + 9))
            p.save()
            p.translate(round(x), y)
            box(p, -8, 3, 17, 4, "#550e0e1b")
            stride = round(2 * math.sin(f * 18)) if f < 0.34 else 0
            for d in (-1, 1):
                box(p, 3 * d - 2, -1 + d * stride, 4, 6, EDGE)
                box(p, d * 7 - 1, -4 + d * stride, 3, 4, "#edb584")
            panel(p, -7, -9, 15, 10, "#343746")
            box(p, -2, -8, 5, 4, "#eee9df")
            box(p, 0, -6, 2, 5, "#ba5954")
            look = (1 if u > x else -1) if pred else 0
            head(p, look, -13, 7, True)
            p.restore()
            self.targets = []
            for desk in range(9):
                cx, cy = DESKS[desk]
                box(p, cx - 41, cy - 7, 86, 24, "#4c261c21")
                panel(p, cx - 42, cy - 12, 84, 24, "#795437")
                panel(p, cx - 42, cy - 12, 84, 20, "#b88156")
                box(p, cx - 41, cy - 11, 82, 1, "#e2af77")
                for i in [desk * 2, desk * 2 + 1]:
                    u, v = SEATS[i]
                    if target == i:
                        rect(p, u - 20, v - 16, 40, 36, "#4fffdf53", 3, "#fff08c")
                    p.save()
                    p.translate(u, v)
                    p.scale(1.13, 1.13)
                    pupil(
                        p, 0, 0, i, r.students[i], t, i == self.index, r.confidence[i]
                    )
                    p.restore()
                    rect(
                        p,
                        u - 9,
                        v + 19,
                        18,
                        11,
                        "#ffe696" if target == i else "#443932",
                        3,
                    )
                    text(
                        p,
                        u - 9,
                        v + 19,
                        18,
                        11,
                        f"{i + 1:02}",
                        EDGE if target == i else "#fff2db",
                        7,
                        True,
                    )
                    self.targets.append(
                        QRectF(ox + (u - 20) * k, oy + (v - 18) * k, 40 * k, 49 * k)
                    )


class Chart(QWidget):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.episodes = None
        self.compare = False
        self.setMouseTracking(True)
        self.setMinimumHeight(132)
        self.setAccessibleName("Балл, доля выбывших и доля проверок с телефоном")

    def mouseMoveEvent(self, event):
        if not self.episodes or not self.lines:
            return super().mouseMoveEvent(event)
        target = (event.position().x() - 60) * self.episodes[-1] / max(1, self.width()-80)
        i = min(range(len(self.episodes)), key=lambda k: abs(self.episodes[k]-target))
        labels = "ABCD" if self.compare else ("Балл", "Выбыло, %", "Телефон на проверках, %")
        values = [f"{name}   {value:.2f}" for name, value in zip(labels, self.lines[i])]
        QToolTip.showText(event.globalPosition().toPoint(),
                          "\n".join([f"Эпизод {self.episodes[i]}", *values]), self)

    def paintEvent(self, e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width() - 80, self.height() - 59
            left, top = 60, 12
            p.save()
            p.translate(0, h + top)
            p.rotate(-90)
            text(p, 0, 0, h, 18, "Пропуски" if self.compare else "Балл / %", FAINT, 12)
            p.restore()
            ceiling = 100
            if self.episodes is not None:
                peak = max((max(values) for values in self.lines), default=0)
                ceiling = max(40, 20 * math.ceil(peak / 20))
            for v in range(0, ceiling + 1, ceiling // 4):
                y = top + h * (1 - v / ceiling)
                text(p, 22, y - 9, 33, 18, v, FAINT, 12)
                p.setPen(QPen(QColor("#323d4d"), 1))
                p.drawLine(QPointF(left, y), QPointF(left + w, y))
            n = len(self.lines)
            text(p, left, h + top + 23, w, 20, "Эпизод", FAINT, 12)
            if not n:
                text(p, left, top + h / 2 - 9, w, 18, "Нет данных обучения", FAINT, 13)
                return
            axis = self.episodes if self.episodes is not None else range(1, n + 1)
            def x_at(i):
                return left + w * (axis[i] - axis[0]) / max(1, axis[-1] - axis[0])

            ticks = min(n, max(2, min(9, w // 100)))
            last_x = left - 100
            for j in range(ticks):
                i = round(j * (n - 1) / max(1, ticks - 1))
                x = x_at(i)
                if i < n - 1 and (x - last_x < 55 or x_at(n - 1) - x < 55):
                    continue
                text(p, x - 25, top + h + 3, 50, 18, axis[i], FAINT, 12)
                last_x = x
            stride = 1 if self.episodes is not None else max(1, math.ceil(n / w))
            indices = [*range(0, n - 1, stride), n - 1]
            colors = (MINT, RED, BLUE, GOLD) if self.compare else (MINT, RED, BLUE)
            # A and C often coincide. Draw the fixed control last with gaps.
            for j in ((1, 2, 3, 0) if self.compare else range(3)):
                pen = QPen(QColor(colors[j]), 2)
                if self.compare and j == 0:
                    pen.setStyle(Qt.PenStyle.DashLine)
                p.setPen(pen)
                points = [
                    QPointF(
                        x_at(i),
                        top + h * (1 - self.lines[i][j] / ceiling),
                    )
                    for i in indices
                ]
                if n == 1:
                    p.drawEllipse(points[0], 2, 2)
                else:
                    p.drawPolyline(points)
                    if self.episodes is not None and n <= 40:
                        for point in points:
                            p.drawEllipse(point, 2, 2)

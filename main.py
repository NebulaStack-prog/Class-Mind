"""ClassMind desktop prototype. Python 3.11+ and PySide6 Essentials."""
import csv
import json
import sys
from dataclasses import asdict
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QVBoxLayout,
    QPushButton,QComboBox,QSpinBox,QFrame,QTabWidget,QPlainTextEdit,QFileDialog,
    QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox,QScrollArea)
from patrol import ROUTES
from model import Config,Room,compare,POLICIES,ACTIONS,GOALS
from view import Classroom,Chart,MINT,RED,FAINT,INK,GOLD

STYLE="""
QWidget{background:#0b1525;color:#e7f2fe;font:14px "Segoe UI","DejaVu Sans"}
QFrame#card,QWidget#side{background:#142338;border-radius:12px}
QLabel{background:transparent}
QPushButton,QComboBox,QSpinBox{background:#20334c;border:1px solid #364b66;border-radius:7px;padding:7px 10px}
QPushButton{font-weight:600}
QPushButton:hover{background:#2c4665}
QPushButton#go{background:#61e1c0;color:#0c2430;border-color:#61e1c0}
QPushButton#go:hover{background:#8ff0d6}
QPushButton:disabled,QComboBox:disabled,QSpinBox:disabled{color:#8293ac;background:#192940}
QPushButton:focus,QComboBox:focus,QSpinBox:focus{border:2px solid #ffb56a}
QTabWidget::pane{border:0}
QTabBar::tab{padding:9px 22px;color:#91a7c3;border-bottom:2px solid #22344d}
QTabBar::tab:selected{color:#61e1c0;border-bottom:2px solid #61e1c0}
QPlainTextEdit,QTableWidget{background:#142338;border:0;border-radius:8px;selection-background-color:#355574;padding:5px}
QHeaderView::section{background:#20334c;color:#b8cde4;border:0;padding:7px}
QScrollArea{border:0}
"""


def label(s, size=14, color=INK, bold=False):
    a=QLabel(s)
    a.setStyleSheet(f"font-size:{size}px;color:{color};font-weight:{700 if bold else 400}")
    return a


def button(name, fn, primary=False):
    b=QPushButton(name)
    if primary:
        b.setObjectName("go")
    b.clicked.connect(fn)
    return b


def spin(lo,hi,val):
    a=QSpinBox()
    a.setRange(lo,hi)
    a.setValue(val)
    return a


def combo(items):
    a=QComboBox()
    a.addItems(items)
    return a


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ClassMind  •  NESTIMS Research")
        self.setStyleSheet(STYLE)
        self.resize(1160,850)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.train_timer=QTimer(self)
        self.train_timer.timeout.connect(self.train_batch)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        body=QWidget()
        body.setMinimumSize(995,710)
        scroll.setWidget(body)
        shell=QVBoxLayout(self)
        shell.setContentsMargins(0,0,0,0)
        shell.addWidget(scroll)
        root=QVBoxLayout(body)
        root.setContentsMargins(22,16,22,18)
        root.setSpacing(12)
        top=QHBoxLayout()
        top.addWidget(label("ClassMind",26,MINT,True))
        top.addWidget(label("   /   NESTIMS   RESEARCH     0.4",12,FAINT,True))
        top.addStretch()
        self.status=label("",13,MINT,True)
        top.addWidget(self.status)
        self.settings=button("Настройки класса",self.show_settings)
        top.addWidget(self.settings)
        root.addLayout(top)
        self.panel=QWidget()
        self.panel.hide()
        controls=QHBoxLayout()
        self.mode=combo(["Контрольная","Практика с ИИ"])
        self.count=spin(1,30,30)
        self.limit=combo(["180 с","240 с","300 с"])
        self.risk=spin(0,100,10)
        self.route=combo(ROUTES)
        self.rules=combo(["Мягкие","Строгие","Сразу"])
        self.teachers=spin(1,3,1)
        self.rules.currentIndexChanged.connect(self.rules_changed)
        self.seed=spin(0,99999,28)
        self.goal=combo(GOALS)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.goal.setEnabled(False)
        self.inputs=[self.mode,self.count,self.limit,self.goal,self.teachers,self.route,self.rules,self.risk,self.seed]
        lower=QHBoxLayout()
        for widget,name in zip(self.inputs,("Сценарий","Ученики","Время","Цель агента","Преподаватели","Маршрут","Правила","Риск, %","Seed")):
            col=QVBoxLayout()
            col.addWidget(label(name,12,FAINT))
            widget.setAccessibleName(name)
            col.addWidget(widget)
            (controls if widget in self.inputs[:4] else lower).addLayout(col)
        self.apply=button("Применить",self.new)
        controls.addWidget(self.apply,0,Qt.AlignmentFlag.AlignBottom)
        box=QVBoxLayout(self.panel)
        box.setContentsMargins(0,0,0,0)
        box.addLayout(controls)
        box.addLayout(lower)
        self.rule_info=label("",12,GOLD)
        self.rule_info.setWordWrap(True)
        box.addWidget(self.rule_info)
        self.rules_changed()
        root.addWidget(self.panel)
        self.tabs=QTabWidget()
        root.addWidget(self.tabs,1)
        sim=QWidget()
        self.tabs.addTab(sim,"Аудитория")
        layout=QHBoxLayout(sim)
        layout.setContentsMargins(0,10,0,0)
        left=QVBoxLayout()
        layout.addLayout(left,1)
        self.guide=label("",13,INK,True)
        self.guide.setFixedHeight(39)
        self.guide.setWordWrap(True)
        left.addWidget(self.guide)
        self.board=Classroom()
        left.addWidget(self.board,1)
        self.legend=label("",12,FAINT)
        left.addWidget(self.legend)
        side=QWidget()
        side.setObjectName("side")
        side.setFixedWidth(293)
        layout.addWidget(side)
        col=QVBoxLayout(side)
        col.setContentsMargins(16,14,16,12)
        col.addWidget(label("СРЕДНИЙ БАЛЛ",11,FAINT,True))
        self.score=label("",26,MINT,True)
        col.addWidget(self.score)
        self.stats=label("",13,INK)
        col.addWidget(self.stats)
        col.addWidget(label("УЧЕНИК",11,FAINT,True))
        self.student=combo([])
        self.student.setAccessibleName("Выбранный ученик")
        self.student.currentIndexChanged.connect(self.inspect)
        self.board.picked.connect(self.student.setCurrentIndex)
        col.addWidget(self.student)
        self.warning=label("",13,GOLD,True)
        col.addWidget(self.warning)
        self.focus_info=label("",13,MINT,True)
        col.addWidget(self.focus_info)
        self.details=label("",13)
        col.addWidget(self.details)
        self.history=QPlainTextEdit()
        self.history.setAccessibleName("Последние решения")
        self.history.setReadOnly(True)
        self.history.setMinimumHeight(60)
        self.history.setStyleSheet("background:#0f1d30;font-size:12px")
        col.addWidget(self.history,1)
        bar=QHBoxLayout()
        left.addLayout(bar)
        self.policy=combo(POLICIES)
        self.policy.setAccessibleName("Стратегия класса")
        self.policy.currentIndexChanged.connect(self.restart)
        self.play=button("Старт",self.toggle,True)
        self.single=button("Шаг",self.step)
        self.reset=button("Сначала",self.restart)
        self.speed=combo(["×1","×2","×5","×20"])
        self.speed.setAccessibleName("Скорость")
        self.speed.setCurrentIndex(1)
        self.speed.currentIndexChanged.connect(self.change_speed)
        for w in (self.policy,self.play,self.single,self.reset,self.speed):
            bar.addWidget(w)
        lab=QWidget()
        self.tabs.addTab(lab,"Лаборатория RL")
        labbox=QVBoxLayout(lab)
        line=QHBoxLayout()
        labbox.addLayout(line)
        self.episodes=spin(1,10000,300)
        self.episodes.setAccessibleName("Дополнительные эпизоды")
        self.train=button("Обучить",self.begin,True)
        self.test=button("Сравнить стратегии",self.evaluate)
        self.export=button("Экспорт CSV",self.save)
        for w in (label("Эпизоды"),self.episodes,self.train,self.test,self.export):
            line.addWidget(w)
        line.addStretch()
        self.progress=label("",13,FAINT)
        line.addWidget(self.progress)
        self.graph_key=label("",12,FAINT)
        labbox.addWidget(self.graph_key)
        self.chart=Chart()
        labbox.addWidget(self.chart,1)
        self.caption=label("",13,INK,True)
        labbox.addWidget(self.caption)
        self.table=QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(["Стратегия","Балл из 100","Удалены, %","Через 7 дней"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(205)
        labbox.addWidget(self.table)
        self.note=label("",12,FAINT)
        self.note.setWordWrap(True)
        root.addWidget(self.note)
        self.new()

    def show_settings(self):
        self.panel.setVisible(self.panel.isHidden())

    def rules_changed(self):
        index=self.rules.currentIndex()
        self.risk.setEnabled(index!=2)
        if index==2 and not hasattr(self,"saved_risk"):
            self.saved_risk=self.risk.value()
            self.risk.setValue(100)
        elif index!=2 and hasattr(self,"saved_risk"):
            self.risk.setValue(self.saved_risk)
            del self.saved_risk
        self.rule_info.setText(("Сначала предупреждение, затем удаление.",
            "При обнаружении ученик выбывает без предупреждения.",
            "Телефон в секторе любого преподавателя – сразу удаление. Риск всегда 100%.")[index]
            +" Применение настроек сбросит обучение.")

    def mode_changed(self):
        self.goal.setCurrentIndex(self.mode.currentIndex())
        self.goal.setEnabled(bool(self.mode.currentIndex()))
        self.policy.model().item(3).setEnabled(self.room.cfg.hints)

    def new(self):
        c=Config(self.count.value(),180+60*self.limit.currentIndex(),self.risk.value(),
                 self.goal.currentIndex(),self.seed.value(),bool(self.mode.currentIndex()),self.rules.currentIndex()==0,self.route.currentIndex(),
                 self.teachers.value(),self.rules.currentIndex()==2)
        self.panel.hide()
        self.room=Room(c)
        self.board.room=self.room
        self.policy.model().item(3).setEnabled(c.hints)
        self.policy.setCurrentIndex(0)
        self.student.clear()
        self.student.addItems([f"Агент  {i+1:02}" for i in range(c.size)])
        self.raw=[]
        self.train.setText("Обучить")
        self.graph_key.setText("Среднее за 20 эпизодов    •    бирюзовый – балл    /    коралловый – удалены, %" + ("    /    синий – через 7 дней" if c.hints else ""))
        self.chart.lines=[]
        self.chart.update()
        self.legend.setWordWrap(True)
        self.legend.setText("Синий – сам    •    Оранжевый – готовый ответ" + ("    •    Мятный – подсказка" if c.hints else "") + ("    •    !  Предупреждение" if c.gentle else "") + "    •    ×  Выбыл")
        self.note.setText(f"Активно     {self.mode.currentText()}   /   {c.size} уч.   /   {GOALS[c.goal]}   /   {c.limit} с   /   {ROUTES[c.route]}   /   преподавателей {c.teachers}   /   риск {c.risk}%   /   правила «{self.rules.currentText()}»   /   seed {c.seed}")
        self.restart()
        self.evaluate()

    def restart(self):
        self.timer.stop()
        self.room.policy=self.policy.currentIndex()
        self.room.reset(90000)
        self.refresh()

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
        else:
            if self.room.done:
                self.restart()
            self.timer.start()
            self.change_speed()
        self.refresh()

    def change_speed(self):
        self.timer.setInterval((1000,500,200,50)[self.speed.currentIndex()])
        self.board.sync(self.timer.isActive(),self.timer.interval())

    def step(self):
        self.timer.stop()
        self.tick()

    def tick(self):
        self.room.step()
        if self.room.done:
            self.timer.stop()
        self.refresh()

    def refresh(self):
        if self.timer.isActive():
            self.room.begin_actions()
        self.board.sync(self.timer.isActive(),self.timer.interval())
        a,b,c=self.room.metrics()
        r=self.room
        warned=sum(s.warned and s.status!="Удалён" for s in r.students)
        if r.done:
            guide=f"Итог – {r.cfg.size-len(r.events)} из {r.cfg.size} остались в классе. Средний балл {a:.1f}. "
            guide+="Сравни стратегии во вкладке «Лаборатория RL»."
        elif not r.time:
            guide="Нажми «Старт» и выбери парту. Цветные секторы показывают поле зрения преподавателей."
        elif r.cfg.instant:
            guide="Телефон в поле зрения любого преподавателя – сразу удаление. Полоска над головой означает остановку."
        else:
            guide=("Первое нарушение – предупреждение, второе – выход из теста." if r.cfg.gentle else "Первое нарушение – выход из теста.")
            guide+=f" Риск для готового ответа в секторе – {min(100,r.cfg.risk+100*r.alert):.1f}%."
        if not r.done and not r.policy and not self.raw:
            guide+=" Пока ученики выбирают случайно."
        self.guide.setText(guide)
        self.status.setText("Эпизод завершён" if self.room.done else "Идёт тест" if self.timer.isActive() else "Пауза")
        self.play.setText("Пауза" if self.timer.isActive() else "Повторить" if self.room.done else "Старт")
        self.score.setText(f"{a:.1f} / 100")
        self.stats.setText(f"Выбыли   {len(r.events)} из {r.cfg.size}"+(f"\nС предупреждением   {warned}" if r.cfg.gentle else "")+
                           (f"\nЧерез неделю   {c:.1f}" if self.room.done and self.room.cfg.hints else ""))
        self.inspect()
        self.board.update()
        self.progress.setText(f"Обучено   {len(self.raw)}")
        self.policy.setItemText(0, "RL · обучены" if self.raw else "RL · новички")

    def inspect(self):
        i=self.student.currentIndex()
        if i<0 or i>=len(self.room.students):
            return
        self.board.index=i
        self.board.update()
        s=self.room.students[i]
        action=ACTIONS[s.action] if s.action>=0 and s.status=="Пишет" else s.status
        self.warning.setText("Выбыл · баллы обнулены" if s.status=="Удалён" else "Есть предупреждение" if s.warned else "Без нарушений")
        self.focus_info.setText(("В поле зрения" if s.watched else "Вне поля зрения") if s.status=="Пишет" else "Тест завершён")
        if s.status=="Пишет":
            action=("Пишет сам","Смотрит в телефон","Читает подсказку")[s.action] if s.action>=0 else "Ждёт начала"
        self.details.setText(f"{action}  ·  {s.score} балл.\nОтвечено   {s.answered}/100\nСам   {s.counts[0]}    ИИ   {s.counts[1]}    Подск.   {s.counts[2]}")
        self.history.setPlainText("\n".join(f"{t:3} с   {a}   •   {v}" for t,a,v in reversed(s.log[-8:])) or "Здесь появятся решения.\n\nСам – 1 вопрос за 2 с.\nГотовый ответ – до 3 за 3 с." + ("\nПодсказка – 1 за 3 с." if self.room.cfg.hints else ""))

    def begin(self):
        if self.train_timer.isActive():
            self.finish_training()
            return
        self.timer.stop()
        self.refresh()
        self.target=len(self.raw)+self.episodes.value()
        if self.target>90000:
            QMessageBox.information(self,"Лимит","До 90 000 эпизодов на класс. Уменьшите число эпизодов или создайте новый класс.")
            return
        self.trainer=Room(self.room.cfg)
        self.trainer.tables=self.room.tables
        for w in self.inputs+[self.settings,self.apply,self.test,self.export,self.episodes,self.tabs.widget(0)]:
            w.setEnabled(False)
        self.train.setText("Остановить")
        self.status.setText("Обучение Q-learning")
        self.table.setRowCount(0)
        self.caption.setText("После обучения появится сравнение на 20 отдельных тестах")
        self.train_timer.start(1)

    def train_batch(self):
        for _ in range(min(5,self.target-len(self.raw))):
            self.raw.append(self.trainer.run(len(self.raw),True))
            tail=self.raw[-20:]
            self.chart.lines.append(tuple(sum(x[j] for x in tail)/len(tail) for j in range(3 if self.room.cfg.hints else 2)))
        self.chart.update()
        self.progress.setText(f"{len(self.raw)} / {self.target}")
        if len(self.raw)>=self.target:
            self.finish_training()

    def finish_training(self):
        self.train_timer.stop()
        for w in self.inputs+[self.settings,self.apply,self.test,self.export,self.episodes,self.tabs.widget(0)]:
            w.setEnabled(True)
        self.goal.setEnabled(bool(self.mode.currentIndex()))
        self.rules_changed()
        self.train.setText("Обучить ещё")
        self.policy.setCurrentIndex(0)
        self.restart()
        self.evaluate()

    def evaluate(self):
        self.rows=compare(self.room)
        self.table.setRowCount(len(self.rows))
        self.caption.setText(f"20 контрольных запусков   /   {self.room.cfg.size} уч.   /   Q-learning после {len(self.raw)} эпизодов")
        for i,row in enumerate(self.rows):
            for j,val in enumerate(row):
                content=str(val) if not j else f"{val:.2f}"
                if j==3 and not self.room.cfg.hints:
                    content="–"
                self.table.setItem(i,j,QTableWidgetItem(content))

    def save(self):
        path,_=QFileDialog.getSaveFileName(self,"Экспорт сравнения","ClassMind.csv","CSV (*.csv)")
        if not path:
            return
        try:
            with open(path,"w",newline="",encoding="utf-8-sig") as file:
                writer=csv.writer(file,delimiter=";")
                writer.writerow(["settings",json.dumps(asdict(self.room.cfg))])
                writer.writerow(["episodes",len(self.raw),"evaluation",20])
                writer.writerow(["policy","score","removed_pct","delayed"])
                for name,a,b,c in self.rows:
                    writer.writerow([name,a,b,c if self.room.cfg.hints else ""])
                writer.writerow(["episode","score","removed_pct","delayed"])
                for i,(a,b,c) in enumerate(self.raw,1):
                    writer.writerow([i,a,b,c if self.room.cfg.hints else ""])
        except OSError as exc:
            QMessageBox.warning(self,"Ошибка записи",str(exc))


if __name__=="__main__":
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    w=App()
    w.show()
    sys.exit(app.exec())

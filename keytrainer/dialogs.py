import sqlite3
from .school_csv import HEADERS, import_roster, result_cells, write_csv
import csv
import html
import json
from datetime import datetime,timedelta
from .exchange import import_report
from pathlib import Path
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QColor,QPainter,QPen,QTextDocument
from PyQt5.QtWidgets import (QCheckBox,QComboBox,QDialog,QDialogButtonBox,QFileDialog,QFormLayout,
    QHBoxLayout,QHeaderView,QInputDialog,QLabel,QLineEdit,QListWidget,QMessageBox,QPlainTextEdit,
    QPushButton,QSpinBox,QTableWidget,QTableWidgetItem,QVBoxLayout,QWidget)
from .content import LAYOUTS

LIMIT = 2*1024*1024


def read_file(path, encoding="utf-8-sig"):
    with open(path,"rb") as stream:
        data=stream.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError("Допускаются файлы до 2 МиБ")
    return data.decode(encoding)


def button(text,fn):
    b=QPushButton(text)
    b.clicked.connect(lambda checked=False: fn())
    return b


def options(names, selected=None):
    c=QComboBox()
    c.addItems(names)
    if selected is not None:
        c.setCurrentText(str(selected))
    return c


def number(lo,hi,value):
    s=QSpinBox()
    s.setRange(lo,hi)
    s.setValue(value)
    return s


def error(parent,e):
    QMessageBox.warning(parent,"DNO.KeyTrainer",str(e))


def lesson_editor(parent,store,layout):
    d=QDialog(parent)
    d.setWindowTitle("Мастерская уроков")
    d.resize(650,490)
    box=QVBoxLayout(d)
    pick=QComboBox()
    title=QLineEdit()
    title.setPlaceholderText("Название урока")
    lang=options(list(LAYOUTS),layout)
    body=QPlainTextEdit()
    body.setPlaceholderText("Введите текст упражнения")
    for w in (pick,title,lang,body):
        box.addWidget(w)

    def load():
        item=pick.currentData()
        title.setText(item["title"] if item else "")
        lang.setCurrentText(item["layout"] if item else layout)
        body.setPlainText(item["body"] if item else "")

    def reload(selected=None):
        pick.blockSignals(True)
        pick.clear()
        pick.addItem("Новый урок",None)
        for row in store.db.execute("SELECT * FROM lessons ORDER BY id"):
            if row["layout"] not in LAYOUTS:
                continue
            pick.addItem(row["title"],dict(row))
            if row["id"]==selected:
                pick.setCurrentIndex(pick.count()-1)
        pick.blockSignals(False)
        load()

    def values():
        t,b=title.text().strip(),body.toPlainText()
        if not t or not b.strip() or len(t)>160 or len(b)>100000:
            raise ValueError("Укажите название до 160 знаков и текст до 100 000 знаков")
        return t,lang.currentText(),b

    def save():
        try:
            t,l,b=values()
            item=pick.currentData()
            with store.db:
                if item:
                    store.db.execute("UPDATE lessons SET title=?,layout=?,body=? WHERE id=?",(t,l,b,item["id"]))
                    key=item["id"]
                else:
                    key=store.db.execute("INSERT INTO lessons(title,layout,body) VALUES(?,?,?)",(t,l,b)).lastrowid
            reload(key)
        except ValueError as e:
            error(d,e)

    def duplicate():
        t,l,b=title.text(),lang.currentText(),body.toPlainText()
        pick.setCurrentIndex(0)
        title.setText((t+" · копия")[:160])
        lang.setCurrentText(l)
        body.setPlainText(b)

    def generate():
        import random
        chars,ok=QInputDialog.getText(d,"Генератор","Введите изучаемые символы")
        if ok and chars.strip():
            body.setPlainText(" ".join("".join(random.choices(chars,k=4)) for _ in range(12)))

    def check():
        layout=LAYOUTS[lang.currentText()]
        available=set("".join(layout["rows"]+layout["shift"])+" \n\t")
        missing=sorted(set(body.toPlainText())-available)
        QMessageBox.information(d,"Проверка раскладки","Дополнительный способ ввода: "+" ".join(missing) if missing else "Все символы доступны на раскладке.")

    aux=QHBoxLayout()
    for name,fn in [("Дублировать",duplicate),("Сгенерировать текст",generate),("Проверить клавиши",check)]:
        aux.addWidget(button(name,fn))
    box.addLayout(aux)

    def exchange(write):
        try:
            if write:
                t,l,b=values()
                path=QFileDialog.getSaveFileName(d,"Экспорт урока","урок.json","JSON (*.json)")[0]
                if path:
                    Path(path).write_text(json.dumps(dict(version=1,title=t,layout=l,body=b),ensure_ascii=False,indent=2),encoding="utf-8")
            else:
                path=QFileDialog.getOpenFileName(d,"Импорт урока","","JSON (*.json)")[0]
                if path:
                    obj=json.loads(read_file(path))
                    if not isinstance(obj,dict) or obj.get("version")!=1 or obj.get("layout") not in LAYOUTS or not all(isinstance(obj.get(k),str) and 0<len(obj[k].strip())<=n for k,n in (("title",160),("body",100000))):
                        raise ValueError("Неизвестный формат урока")
                    pick.setCurrentIndex(0)
                    title.setText(obj["title"])
                    lang.setCurrentText(obj["layout"])
                    body.setPlainText(obj["body"])
        except (TypeError,ValueError,OSError) as e:
            error(d,e)

    def remove():
        item=pick.currentData()
        if item and QMessageBox.question(d,"Удаление","Удалить выбранный урок?")==QMessageBox.Yes:
            with store.db:
                store.db.execute("DELETE FROM lessons WHERE id=?",(item["id"],))
            reload()

    bar=QHBoxLayout()
    for label,fn in [("Сохранить",save),("Импорт",lambda:exchange(False)),("Экспорт",lambda:exchange(True)),("Удалить",remove)]:
        bar.addWidget(button(label,fn))
    box.addLayout(bar)
    pick.currentIndexChanged.connect(load)
    reload()
    d.exec_()


METRICS={"Чистая скорость":"net","Первая точность, %":"first","Ошибки":"errors","Медиана реакции, мс":"median_ms","Неравномерность":"variation"}


class Plot(QWidget):
    def __init__(self):
        super().__init__()
        self.values=[]
        self.setMinimumHeight(150)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        if not self.values:
            p.drawText(self.rect(),Qt.AlignCenter,"Пока нет результатов")
            return
        maximum=max(1,max(self.values))
        p.setPen(self.palette().text().color())
        p.drawText(5,20,f"{maximum:.1f}")
        p.drawText(5,h-9,"0")
        points=[QPointF(54+i*(w-76)/max(1,len(self.values)-1),h-16-v*(h-38)/maximum) for i,v in enumerate(self.values)]
        p.setPen(QPen(QColor("#258473"),3))
        for a,b in zip(points,points[1:]):
            p.drawLine(a,b)
        for a in points:
            p.drawEllipse(a,3,3)


def report(parent,store,uid=None):
    d=QDialog(parent)
    d.setWindowTitle("Ведомость класса" if uid is None else "Моя статистика")
    d.resize(860,550)
    box=QVBoxLayout(d)
    rows=store.history(uid)
    group=options(["По занятиям","По дням"])
    metric=options(list(METRICS))
    person=options(["Все профили"]+sorted({r["name"] for r in rows}))
    bar=QHBoxLayout()
    period=options(["Всё время","7 дней","30 дней","Предыдущие 7 дней","Предыдущие 30 дней"])
    mode=options(["Все режимы"]+sorted({r["mode"] for r in rows}))
    lang=options(["Все раскладки"]+list(LAYOUTS))
    for w in (person,period,mode,lang,group,metric):
        bar.addWidget(w)
    box.addLayout(bar)
    plot=Plot()
    box.addWidget(plot)
    table=QTableWidget()
    box.addWidget(table)
    labels=HEADERS
    def filtered():
        now=datetime.utcnow()
        span=7 if period.currentIndex() in (1,3) else 30
        end=now-timedelta(days=span) if period.currentIndex()>=3 else now
        start=end-timedelta(days=span)
        return [r for r in rows if (person.currentIndex()==0 or person.currentText()==r["name"])
                and (not mode.currentIndex() or mode.currentText()==r["mode"])
                and (not lang.currentIndex() or lang.currentText()==r["layout"])
                and (not period.currentIndex() or start<=datetime.fromisoformat(r["stamp"])<=end)]
    cells=result_cells
    def refresh():
        data=filtered()
        table.setColumnCount(len(labels))
        table.setHorizontalHeaderLabels(labels)
        table.setRowCount(len(data))
        series={}
        for i,r in enumerate(data):
            for j,v in enumerate(cells(r)):
                table.setItem(i,j,QTableWidgetItem(v))
            val=r["metrics"][METRICS[metric.currentText()]]
            if val is not None:
                series.setdefault(i if group.currentIndex()==0 else r["stamp"][:10],[]).append(val)
        table.resizeColumnsToContents()
        plot.values=[sum(v)/len(v) for v in series.values()]
        plot.update()
    for w in (group,person,metric,mode,lang,period):
        w.currentIndexChanged.connect(refresh)
    def export():
        path=QFileDialog.getSaveFileName(d,"Сохранить отчёт","результаты.csv","CSV (*.csv);;JSON (*.json);;HTML (*.html);;PDF (*.pdf)")[0]
        if not path:
            return
        data=filtered()
        try:
            suffix=Path(path).suffix.lower()
            if suffix==".csv":
                write_csv(path,data)
            elif suffix==".json":
                Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
            elif suffix in (".html",".pdf"):
                markup="<meta charset=utf-8><h1>DNO.KeyTrainer</h1><table>"+ "".join("<tr>"+ "".join("<td>"+html.escape(v)+"</td>" for v in row)+"</tr>" for row in [labels]+[cells(r) for r in data])+"</table>"
                if suffix==".html":
                    Path(path).write_text(markup,encoding="utf-8")
                else:
                    from PyQt5.QtPrintSupport import QPrinter
                    pr=QPrinter()
                    pr.setOutputFormat(QPrinter.PdfFormat)
                    pr.setOutputFileName(path)
                    doc=QTextDocument()
                    doc.setHtml(markup)
                    doc.print_(pr)
            else:
                raise ValueError("Выберите расширение CSV, JSON, HTML или PDF")
        except (OSError,ValueError,ImportError) as e:
            error(d,e)
    box.addWidget(button("Экспорт отчёта…",export))
    refresh()
    d.exec_()


def school(parent,store):
    d=QDialog(parent)
    d.setWindowTitle("Учитель · локальный класс")
    form=QFormLayout(d)
    pupil=QComboBox()
    def populate():
        pupil.clear()
        for u in store.users():
            pupil.addItem(f"{u['class']}  {u['name']}".strip(),u["id"])
    populate()
    form.addRow("Ученик",pupil)
    def save_csv(template):
        filename = "список-класса.csv" if template else "результаты.csv"
        path = QFileDialog.getSaveFileName(d, "Сохранить CSV", filename, "CSV (*.csv)")[0]
        if path:
            try:
                write_csv(path, None if template else store.history())
            except (OSError, sqlite3.Error) as exc:
                error(d, exc)

    def roster(manual=False):
        try:
            if manual:
                group, ok = QInputDialog.getText(d, "Добавление учеников", "Класс")
                if not ok:
                    return
                text, ok = QInputDialog.getMultiLineText(d, "Список класса", "По одному имени на строку")
                if not ok:
                    return
            else:
                path = QFileDialog.getOpenFileName(d, "Список учеников", "", "CSV (*.csv)")[0]
                if not path:
                    return
                text, group = read_file(path), None
            count = import_roster(store.db, text, group)
            populate()
            QMessageBox.information(d, "Список класса", f"Обработано записей: {count}")
        except (OSError, ValueError, csv.Error, sqlite3.Error) as exc:
            error(d, exc)

    form.addRow(button("Скачать шаблон CSV…", lambda: save_csv(True)), button("Загрузить список CSV…", roster))
    form.addRow(button("Ввести список вручную…", lambda: roster(True)), button("Скачать результаты CSV…", lambda: save_csv(False)))
    title=QLineEdit()
    body=QPlainTextEdit()
    goal=number(0,100,95)
    form.addRow("Название задания",title)
    form.addRow("Текст",body)
    form.addRow("Точность с первой попытки, %",goal)
    everyone=QCheckBox("Назначить всему классу выбранного ученика")
    form.addRow(everyone)
    def assign():
        if not title.text().strip() or not body.toPlainText().strip():
            return error(d,"Введите название и текст задания")
        with store.db:
            targets=[pupil.currentData()]
            if everyone.isChecked():
                group=store.db.execute("SELECT class FROM users WHERE id=?",(pupil.currentData(),)).fetchone()[0]
                if not group:
                    return error(d,"Сначала укажите класс в профиле ученика")
                targets=[row[0] for row in store.db.execute("SELECT id FROM users WHERE class=?",(group,))]
            store.db.executemany("INSERT INTO assignments(uid,title,body,goal) VALUES(?,?,?,?)",
                                 [(uid,title.text(),body.toPlainText(),goal.value()) for uid in targets])
        QMessageBox.information(d,"Учитель","Задание доступно ученику в режиме «Задания учителя».")
    form.addRow(button("Назначить ученику",assign))
    def receive():
        path=QFileDialog.getOpenFileName(d,"Ведомость с другого компьютера","","JSON (*.json)")[0]
        if path:
            try:
                count=import_report(store,json.loads(read_file(path)))
                populate()
                QMessageBox.information(d,"Импорт",f"Добавлено занятий: {count}")
            except (ValueError,OSError,OverflowError) as e:
                error(d,e)
    form.addRow(button("Открыть ведомость…",lambda:report(d,store)),button("Импорт ведомости…",receive))
    d.exec_()

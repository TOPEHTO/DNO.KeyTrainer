from collections import Counter
from datetime import date,timedelta
from PyQt5.QtWidgets import QDialog,QVBoxLayout,QLabel,QTabWidget,QWidget
from .dialogs import options
from .board import Board,FINGERS,COLORS
from .content import LAYOUTS

NAMES=["Новичок","Ученик","Любитель","Уверенный пользователь","Продвинутый","Профессионал","Эксперт","Мастер","Грандмастер"]
BOUNDS=[60,100,150,200,250,350,450,550]


def achievements(rows,threshold=90):
    passed=[r for r in rows if r["metrics"]["completed"] and (r["metrics"]["first"] or 0)>=threshold]
    best=max((r["metrics"]["net"] for r in passed),default=0)
    days={date.fromisoformat(r["stamp"][:10]) for r in passed}
    day=date.today()
    if day not in days:
        day-=timedelta(days=1)
    streak=0
    while day in days:
        streak+=1
        day-=timedelta(days=1)
    return NAMES[sum(best>=x for x in BOUNDS)],best,len(passed),streak


def details(parent,store,uid):
    d=QDialog(parent)
    d.setWindowTitle("Рекорды и карта ошибок")
    d.resize(750,460)
    box=QVBoxLayout(d)
    rows=store.history(uid)
    prefs=store.settings(uid)
    level,speed,count,streak=achievements(rows,prefs.get("goal",90))
    box.addWidget(QLabel(f"{level}   ·   Рекорд {speed:.0f} зн/мин   ·   Успешных занятий {count}   ·   Серия (дней) {streak}"))
    lang=options(list(LAYOUTS),prefs.get("layout","ru"))
    box.addWidget(lang)
    board=Board()
    box.addWidget(board)
    notes=QLabel()
    notes.setWordWrap(True)
    box.addWidget(notes)
    def refresh():
        data=LAYOUTS[lang.currentText()]
        board.layout_data=data
        board.method=prefs.get("method","Классическая")
        board.mapping=prefs.get("mapping",{})
        missed=Counter()
        grams=Counter()
        for row in rows:
            if row["layout"]==lang.currentText():
                missed.update(row["missed"])
                grams.update(row["ngrams"])
        board.heat=missed
        board.update()
        fingers=Counter()
        for r,row in enumerate(data["rows"]):
            for c,char in enumerate(row):
                fingers[board.finger(r,c,char)]+=missed[char]+missed[data["shift"][r][c]]
        notes.setText("Частые ошибки: "+(", ".join(f"{c} ({n})" for c,n in missed.most_common(5)) or "пока нет")+
                      "\nТрудные сочетания: "+(", ".join(f"{c} ({n})" for c,n in grams.most_common(5)) or "пока нет")+
                      "\nПо текущей карте пальцев (расчёт): "+(", ".join(f"{FINGERS[f]} — {n}" for f,n in fingers.most_common() if n) or "пока нет"))
    lang.currentIndexChanged.connect(refresh)
    refresh()
    d.exec_()

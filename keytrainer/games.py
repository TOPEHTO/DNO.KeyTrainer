import random
import time
from PyQt5.QtCore import Qt,QTimer,QRectF
from PyQt5.QtGui import QColor,QPainter,QFont
from PyQt5.QtWidgets import QWidget,QDialog,QVBoxLayout,QLabel
from .content import LAYOUTS,practice


class Falling(QWidget):
    def __init__(self,lang,words,score):
        super().__init__()
        self.lang,self.words,self.score=lang,words,score
        self.right=self.misses=0
        self.anchor=time.monotonic()
        self.paused=None
        self.token=self.choose()
        self.index=0
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(420,230)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(40)

    def choose(self):
        return (random.choice(practice(self.lang,"Слова").split()) if self.words else random.choice("".join(LAYOUTS[self.lang]["rows"][1:]).strip()))

    def reset(self):
        self.token=self.choose()
        self.index=0
        self.anchor=time.monotonic()
        self.x=random.uniform(.08,.65)
        self.score.setText(f"Поймано  {self.right}     Пропущено  {self.misses}")
        self.update()

    def advance(self):
        if self.paused is not None:
            return
        if time.monotonic()-self.anchor>=6:
            self.misses+=1
            self.reset()
        self.update()

    def focusOutEvent(self,event):
        self.paused=time.monotonic()
        super().focusOutEvent(event)

    def focusInEvent(self,event):
        if self.paused is not None:
            self.anchor+=time.monotonic()-self.paused
            self.paused=None
        super().focusInEvent(event)

    def keyPressEvent(self,event):
        if event.text()==self.token[self.index:self.index+1] and not event.isAutoRepeat():
            self.index+=1
            if self.index==len(self.token):
                self.right+=1
                self.reset()
            self.update()
        else:
            super().keyPressEvent(event)

    def paintEvent(self,event):
        q=QPainter(self)
        q.fillRect(self.rect(),QColor("#18383c"))
        t=min(1,((self.paused or time.monotonic())-self.anchor)/6)
        q.setPen(QColor("#dcfae9"))
        q.setFont(QFont("DejaVu Sans",24))
        q.drawText(int(self.width()*getattr(self,"x",.3)),int(35+t*(self.height()-45)),self.token[self.index:])


def falling(parent,lang,words):
    d=QDialog(parent)
    d.setWindowTitle("Падающие слова" if words else "Падающие буквы")
    box=QVBoxLayout(d)
    score=QLabel()
    board=Falling(lang,words,score)
    board.reset()
    box.addWidget(score)
    box.addWidget(board)
    board.setFocus()
    d.exec_()

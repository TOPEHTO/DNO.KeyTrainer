from PyQt5.QtCore import Qt, QRectF, QPointF
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QWidget

COLORS = ["#debafa","#accdfa","#99e1cb","#f7d39a","#f6c7ac","#99dddd","#afd2f1","#d7b5ea"]
FINGERS = ["левый мизинец","левый безымянный","левый средний","левый указательный",
           "правый указательный","правый средний","правый безымянный","правый мизинец"]


class Board(QWidget):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("Виртуальная клавиатура и подсказка пальца")
        self.setMinimumHeight(217)
        self.expected = self.hit = ""
        self.ok = True
        self.letters = True
        self.mapping = {}
        self.heat = None
        self.geometry_name = "TKL"
        self.method = "Классическая"
        self.layout_data = {}

    def finger(self,row,col,c):
        if self.method == "Своя карта" and c in self.mapping:
            return self.mapping[c]
        pos = col - (row == 0)
        if self.method == "Только левая":
            return min(3,max(0,pos//2))
        if self.method == "Только правая":
            return min(7,4+max(0,pos//2))
        if self.method == "ЫВАМ — ТОЛД":
            pos += -1 if pos <= 4 and row != 3 else (1 if pos>=6 and row!=3 else 0)
        return [0,1,2,3,3,4,4,5,6,7][min(9,max(0,pos))]

    def paintEvent(self,event):
        if not self.layout_data:
            return
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.scale(self.width()/(890 if self.geometry_name=="Полноразмерная" else 740),self.height()/230)
        q.setFont(QFont("DejaVu Sans",10))
        active = -1
        shift = False
        for r,(row,upper) in enumerate(zip(self.layout_data["rows"],self.layout_data["shift"])):
            for c,(char,up) in enumerate(zip(row,upper)):
                x = 28 + [0,19,31,50][r] + c*48
                y = 4 + r*35
                finger = self.finger(r,c,char)
                selected = self.expected in (char,up)
                pressed = bool(self.hit) and self.hit in (char,up)
                if selected:
                    active,shift = finger,self.expected==up and up!=char
                key_color = QColor("#203a52" if selected else COLORS[finger])
                if self.heat is not None:
                    count = self.heat[char]+self.heat[up]
                    key_color = QColor(247, max(90,238-count*15), max(75,228-count*17)) if count else QColor("#dde6e1")
                q.setBrush(key_color)
                q.setPen(QPen(QColor("#bf3939" if pressed and not self.ok else "#11745f"),3) if pressed else Qt.NoPen)
                rect = QRectF(x,y,44,31)
                q.drawRoundedRect(rect,6,6)
                q.setPen(QColor("white" if selected else "#213144"))
                if self.letters:
                    q.drawText(rect,Qt.AlignCenter,up if selected and shift else char)
                q.drawText(QRectF(x+2,y,10,13),Qt.AlignCenter,str(finger+1))
        q.setPen(Qt.NoPen)
        q.setBrush(QColor("#57857e" if self.expected==" " else "#cad5d9"))
        q.drawRoundedRect(QRectF(210,146,250,22),5,5)
        q.setPen(QColor("#172d38"))
        q.drawText(QRectF(210,145,250,22),Qt.AlignCenter,"Пробел")
        for side in range(2):
            x = 125+side*395
            for index,h in enumerate((15,23,27,21) if not side else (21,27,23,15)):
                f = side*4+index
                q.setPen(Qt.NoPen)
                q.setBrush(QColor("#203a52" if active==f else COLORS[f]))
                q.drawRoundedRect(QRectF(x+index*12,205-h,10,h+4),5,5)
            q.setBrush(QColor("#9fb9b1"))
            q.drawRoundedRect(QRectF(x,202,48,19),8,8)
            q.drawRoundedRect(QRectF(x+(43 if not side else -5),198,12,16),5,5)
        if self.geometry_name=="Полноразмерная":
            for r,row in enumerate(("789/","456*","123-","0.,+")):
                for c,char in enumerate(row):
                    rect=QRectF(705+c*40,6+r*35,36,31)
                    q.setBrush(QColor("#accfc6" if char==self.expected else "#d7e0e2"))
                    q.setPen(Qt.NoPen)
                    q.drawRoundedRect(rect,4,4)
                    q.setPen(QColor("#182f31"))
                    q.drawText(rect,Qt.AlignCenter,char)
        if self.geometry_name=="ISO":
            q.setPen(self.palette().text().color())
            q.drawText(QRectF(5,108,55,30),Qt.AlignCenter,"<>")
        hint = FINGERS[active] if active>=0 else {" ":"большой палец","\n":"Enter","\t":"Tab"}.get(self.expected,"")
        if shift:
            hint = "Shift + " + hint
        q.setPen(self.palette().text().color())
        q.drawText(QRectF(190,179,320,39),Qt.AlignCenter,hint)

import html
import re
from PyQt5.QtGui import QKeySequence
import unicodedata
from PyQt5.QtCore import Qt, pyqtSignal, QEvent
from PyQt5.QtWidgets import QLabel, QApplication


class TypingArea(QLabel):
    characters = pyqtSignal(str)
    erase = pyqtSignal()
    lost = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_InputMethodEnabled)
        self.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.setWordWrap(True)
        self.setMargin(16)
        self.setMinimumHeight(90)
        self.setAccessibleName("Поле тренировки")
        self.exam = False

    def event(self,e):
        if e.type()==QEvent.KeyPress and e.key()==Qt.Key_Tab and not e.modifiers():
            self.characters.emit("\t")
            return True
        return super().event(e)

    def keyPressEvent(self,e):
        if self.exam and e.isAutoRepeat():
            return
        if e.matches(QKeySequence.Paste):
            if not self.exam:
                self.characters.emit(QApplication.clipboard().text())
        elif e.key() in (Qt.Key_Backspace,Qt.Key_Delete):
            self.erase.emit()
        elif e.key() in (Qt.Key_Return,Qt.Key_Enter):
            self.characters.emit("\n")
        elif e.text() and all(c.isprintable() for c in e.text()):
            self.characters.emit(unicodedata.normalize("NFC",e.text()))
        else:
            super().keyPressEvent(e)

    def inputMethodEvent(self,e):
        if e.commitString() and (not self.exam or len(e.commitString())==1):
            self.characters.emit(unicodedata.normalize("NFC",e.commitString()))
        e.accept()

    def focusOutEvent(self,e):
        self.lost.emit()
        super().focusOutEvent(e)

    def render_session(self,s,line,blind=False,code=False):
        pos=s.pos
        back=14 if line else 40
        out=[]
        for i in range(max(0,pos-back),pos):
            c=s.typed[i]
            wrong=s.target is not None and c!=s.target[i] and not blind
            out.append('<span style="color:'+('#d44f53' if wrong else '#69968b')+'">'+html.escape(c)+'</span>')
        if s.target is not None:
            here=s.target[pos:pos+1]
            display={" ":"␣","\n":"↵","\t":"⇥"}.get(here,here)
            out.append('<span style="color:white;background:#166556">'+html.escape(display)+'</span>')
            remaining=s.target[pos+1:pos+(30 if line else 125)]
            if code:
                for token in re.findall(r"[A-Za-z_]+|[0-9]+|.",remaining,re.S):
                    value=html.escape(token)
                    if token in ("for","in","print","const","return","int","void","SELECT","FROM","ORDER","BY","true","class"):
                        value='<span style="color:#9b598f">'+value+'</span>'
                    elif token.isdigit():
                        value='<span style="color:#aa6834">'+value+'</span>'
                    out.append(value)
            else:
                out.append(html.escape(remaining))
        self.setText('<span style="white-space:pre-wrap">'+''.join(out).replace("\n","<br>").replace("\t","　")+'</span>')

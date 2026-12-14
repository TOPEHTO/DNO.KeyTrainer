import html
import json
import random
import shutil
import sqlite3
import unicodedata
from collections import Counter
from pathlib import Path

from PyQt5.QtCore import Qt,QTimer,QSettings,QProcess
from PyQt5.QtGui import QFont,QColor,QPalette,QIcon,QBrush,QPixmap
from PyQt5.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,
    QComboBox,QLabel,QProgressBar,QDialog,QDialogButtonBox,QFileDialog,QInputDialog,QMessageBox,
    QCheckBox,QSizePolicy,QShortcut)
from PyQt5.QtGui import QKeySequence
from .analysis_ui import details
from .adaptive import weighted_text
from .board import Board
from .content import CODE,LAYOUTS,course,practice
from .data import Store
from .dialogs import button,number,options,error,read_file,lesson_editor,report,school
from .engine import Session,POLICIES
from .input import TypingArea
from .games import falling
from .profiles import manage
from .imports import import_text
from .media import Media
from .pack_sounds import PACKS

MODES=["Уроки","Слова","Фразы","Свободная печать","Работа над ошибками","Спринт","Марафон","Экзамен",
       "Программирование","Внешний файл","Мои уроки","Задания учителя","Диктант","Гонка","Логическая игра","Падающие буквы","Падающие слова"]


class Window(QMainWindow):
    def __init__(self,store=None):
        super().__init__()
        self.store=store or Store()
        self.setWindowTitle("DNO.KeyTrainer")
        self.setWindowIcon(QIcon(str(Path(__file__).parent/"icon.svg")))
        self.resize(996,704)
        self.class_server=None
        self.remote_task=None
        self.session=None
        self.lesson_index=self.assignment=None
        self.media=Media()
        self.speech=QProcess(self)
        self.desktop_palette=QPalette(QApplication.palette())
        self.config=QSettings("DNO","KeyTrainer")
        self.root=QWidget()
        self.setCentralWidget(self.root)
        box=QVBoxLayout(self.root)
        box.setContentsMargins(30,16,30,16)
        box.setSpacing(8)
        brand=QHBoxLayout()
        brand.addWidget(QLabel("<b>DNO.KeyTrainer</b>"))
        brand.addStretch()
        brand.addWidget(QLabel("Профиль"))
        self.profile=QComboBox()
        brand.addWidget(self.profile)
        box.addLayout(brand)
        self.heading=QLabel("Тренировка")
        self.heading.setObjectName("title")
        box.addWidget(self.heading)
        selectors=QHBoxLayout()
        self.mode=options(MODES)
        self.lang=QComboBox()
        for key,l in LAYOUTS.items():
            self.lang.addItem(l["name"],key)
        self.pick=QComboBox()
        self.pick.setMinimumContentsLength(16)
        self.pick.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for w,weight in [(self.mode,2),(self.lang,2),(self.pick,4)]:
            selectors.addWidget(w,weight)
        box.addLayout(selectors)
        self.tip=QLabel()
        self.tip.setWordWrap(True)
        box.addWidget(self.tip)
        self.area=TypingArea()
        box.addWidget(self.area,2)
        self.area.characters.connect(self.write)
        self.area.erase.connect(self.erase)
        self.area.lost.connect(self.auto_pause)
        self.progress=QProgressBar()
        self.progress.setAccessibleName("Прогресс занятия")
        self.progress.setMaximumHeight(10)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        self.board=Board()
        box.addWidget(self.board,3)
        self.stats=QLabel()
        box.addWidget(self.stats)
        actions=QHBoxLayout()
        self.start_button=button("Начать занятие",self.begin)
        self.start_button.setObjectName("primary")
        self.pause_button=button("Пауза",self.pause)
        self.finish_button=button("Завершить",self.finish)
        for w in (self.start_button,self.pause_button,self.finish_button):
            w.setFocusPolicy(Qt.NoFocus)
            actions.addWidget(w)
        actions.addStretch()
        box.addLayout(actions)
        for name,items in [
            ("Обучение",[("Мастерская уроков",self.editor),("Моя статистика",lambda:report(self,self.store,self.uid)),
                        ("Рекорды и карта ошибок",lambda:details(self,self.store,self.uid)),("Учитель",self.teacher),("Новый профиль",self.new_profile),("Изменить профиль",lambda:manage(self))]),
            ("Сетевой класс",[("Сервер учителя…",lambda:self.classroom_action("server_dialog")),("Подключиться как ученик…",lambda:self.classroom_action("join"))]),
            ("Параметры",[("Настройки тренировки",self.settings),("Музыка",self.music),("Резервная копия базы",self.backup),
                         ("Восстановить копию",self.restore),("Полный экран",self.fullscreen)]),
            ("Справка",[("Как заниматься",self.help)])]:
            menu=self.menuBar().addMenu(name)
            for title,fn in items:
                menu.addAction(title,fn)
        QShortcut(QKeySequence("F11"),self,activated=self.fullscreen)
        QShortcut(QKeySequence("F8"),self,activated=self.pause)
        self.profile.currentIndexChanged.connect(self.load_profile)
        for widget,name in [(self.profile,"Профиль"),(self.mode,"Режим тренировки"),(self.lang,"Раскладка"),(self.pick,"Упражнение")]:
            widget.setAccessibleName(name)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.lang.currentIndexChanged.connect(self.language_changed)
        self.pick.currentIndexChanged.connect(self.preview)
        self.timer=QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.tick)
        self.profiles(self.config.value("last_user",1,type=int))
        self.media.play("launch",self.prefs)

    @property
    def uid(self):
        return self.profile.currentData()

    def profiles(self,selected):
        self.profile.blockSignals(True)
        self.profile.clear()
        for u in self.store.users():
            self.profile.addItem(u["name"],u["id"])
        self.profile.setCurrentIndex(max(0,self.profile.findData(selected)))
        self.profile.blockSignals(False)
        self.load_profile()

    def load_profile(self):
        self.prefs=self.store.settings(self.uid)
        previous_layout = self.prefs.get("layout", "ru")
        if previous_layout not in LAYOUTS:
            layout = "en" if previous_layout in ("dvorak", "colemak") else "ru"
            self.prefs = self.store.settings(self.uid, {"layout": layout, "next_id": 0})
        self.config.setValue("last_user",self.uid)
        self.lang.blockSignals(True)
        self.lang.setCurrentIndex(max(0,self.lang.findData(self.prefs.get("layout","ru"))))
        self.lang.blockSignals(False)
        self.media.restore(self.prefs)
        self.apply_style()
        self.refresh()

    def apply_style(self):
        p=self.prefs
        theme=p.get("theme","Светлая")
        palette=QPalette(self.desktop_palette)
        if theme!="Системная":
            dark=theme in ("Тёмная","Контрастная")
            bg,fg,card=("#14252a","#edf5f0","#21333a") if dark else ("#f3f6f4","#223a36","#ffffff")
            if theme=="Контрастная":
                bg,fg,card="#000000","#ffffff","#000000"
            for role,color in [(QPalette.Window,bg),(QPalette.WindowText,fg),(QPalette.Text,fg),(QPalette.ButtonText,fg),
                               (QPalette.Button,card),(QPalette.Base,card),(QPalette.Highlight,"#176e5d"),(QPalette.HighlightedText,"#ffffff")]:
                palette.setColor(role,QColor(color))
        QApplication.setPalette(palette)
        self.setStyleSheet("""
        QMainWindow { background:palette(window); } QWidget { font-family:'DejaVu Sans'; }
        QPushButton,QComboBox {padding:6px 10px; min-height:18px;}
        QLabel#title {font-size:27px;font-weight:bold;} QPushButton#primary {background:#1c695a;color:white;border-radius:6px;padding:9px 18px;}
        QProgressBar {border:0;background:#dbe5df;border-radius:4px;} QProgressBar::chunk {background:#398c76;border-radius:4px;}
        """)
        self.area.setAutoFillBackground(True)
        area_palette=QPalette(palette)
        if p.get("background"):
            pix=QPixmap(p["background"])
            if not pix.isNull():
                area_palette.setBrush(QPalette.Window,QBrush(pix))
        else:
            area_palette.setColor(QPalette.Window,palette.color(QPalette.Base))
        self.area.setPalette(area_palette)
        self.area.setStyleSheet(f"border-radius:9px;font-family:monospace;font-size:{p.get('font',24)}px;")
        self.board.letters=p.get("letters",True)
        self.board.method=p.get("method","Классическая")
        self.board.geometry_name=p.get("geometry","TKL")
        self.board.mapping=p.get("mapping",{})
        for i in range(self.mode.count()):
            if self.mode.itemText(i) in ("Гонка","Логическая игра","Падающие буквы","Падающие слова"):
                self.mode.model().item(i).setEnabled(p.get("games",True))
        if not self.mode.model().item(self.mode.currentIndex()).isEnabled():
            self.mode.setCurrentIndex(0)
        self.board.setVisible(p.get("board",True))

    def language_changed(self):
        self.prefs=self.store.settings(self.uid,{"layout":self.lang.currentData(),"next_id":0})
        self.refresh()

    def refresh(self):
        mode=self.mode.currentText()
        lang=self.lang.currentData()
        self.pick.blockSignals(True)
        self.pick.clear()
        if mode=="Уроки":
            for title,body,tip in course(lang):
                self.pick.addItem(title,(body,tip))
            self.pick.setCurrentIndex(min(self.pick.count()-1,self.prefs.get("next_id",0)))
        elif mode=="Задания по SSH" and self.remote_task:
            task=self.remote_task
            self.pick.addItem(task["title"],(task["body"],f'Порог точности: {task["goal"]:g}%'))
        elif mode=="Программирование":
            for key,value in CODE.items():
                self.pick.addItem(key,(value,"Соблюдайте регистр, пробелы и переводы строк."))
        elif mode in ("Задания учителя","Мои уроки"):
            rows=(self.store.db.execute("SELECT * FROM assignments WHERE uid=? AND done=0",(self.uid,)) if mode=="Задания учителя"
                  else self.store.db.execute("SELECT * FROM lessons WHERE layout=?",(lang,)))
            for row in rows:
                self.pick.addItem(row["title"],(row["body"],"Наберите заданный текст.",row["id"]))
        else:
            self.pick.addItem(mode)
        self.pick.blockSignals(False)
        self.pick.setVisible(mode in ("Уроки","Задания учителя","Мои уроки","Программирование"))
        self.board.layout_data=LAYOUTS[lang]
        self.preview()

    def preview(self):
        if self.session:
            return
        item=self.pick.currentData()
        mode=self.mode.currentText()
        self.tip.setText(item[1] if item else {
            "Свободная печать":"Печатайте свой текст. Сохраняются только числовые показатели.",
            "Внешний файл":"Выберите локальный файл и проверьте кодировку перед началом.",
            "Логическая игра":"Восстановите пропущенное число в последовательности.",
            "Экзамен":"Контрольная печать длится 60 секунд. Подсказки скрыты.",
            "Диктант":"Слушайте фрагмент и набирайте услышанное.",
        }.get(mode,"Выберите упражнение и начните печатать."))
        empty=self.pick.count()==0
        self.area.setTextFormat(Qt.PlainText)
        self.area.setText(item[0][:155] if item else "Нет назначений" if empty else mode)
        
        self.board.hit=""
        self.board.expected=item[0][:1] if item else ""
        self.board.update()
        self.progress.setValue(0)
        self.stats.setText("Готово к занятию")
        self.start_button.setEnabled(not empty)
        self.pause_button.setEnabled(False)
        self.finish_button.setEnabled(False)

    def begin(self):
        if self.session:
            return
        mode,lang=self.mode.currentText(),self.lang.currentData()
        if mode in ("Падающие буквы","Падающие слова"):
            return falling(self,lang,mode=="Падающие слова")
        item=self.pick.currentData()
        body=item[0] if item else None
        title=self.pick.currentText()
        self.assignment=item[2] if item and mode=="Задания учителя" else None
        self.lesson_index=self.pick.currentIndex() if mode=="Уроки" else None
        p=self.prefs
        self.limit={"Спринт":p.get("seconds",30),"Марафон":900,"Экзамен":60,"Гонка":60}.get(mode,0)
        if mode=="Внешний файл":
            path=QFileDialog.getOpenFileName(self,"Текст для тренировки","","Текст и код (*.txt *.csv *.md *.json *.py *.js *.sql *.html *.yaml *.cpp *.odt *.docx);;Все файлы (*)")[0]
            if not path:
                return
            enc,ok=("utf-8",True) if Path(path).suffix.lower() in (".odt",".docx") else QInputDialog.getItem(self,"Импорт","Кодировка",["utf-8-sig","utf-16","cp1251","koi8-r"],0,False)
            if not ok:
                return
            try:
                body=import_text(path,enc)
            except (ValueError,OSError) as e:
                return error(self,e)
            if not body.strip():
                return error(self,"Файл пуст")
            if QMessageBox.question(self,"Предпросмотр",html.escape(body[:400])+"\n\nНачать тренировку?")!=QMessageBox.Yes:
                return
            title=Path(path).name
        elif mode=="Логическая игра":
            a,b=random.randint(1,20),random.randint(2,9)
            self.tip.setText(f"Продолжите ряд: {a}, {a+b}, {a+2*b}, …")
            body=str(a+3*b)
        elif body is None and mode!="Свободная печать":
            body=weighted_text(lang,self.store.history(self.uid)) if mode=="Работа над ошибками" else practice(lang,mode)
        if mode=="Диктант":
            executable=shutil.which("espeak-ng") or shutil.which("espeak")
            if not executable:
                return error(self,"Для диктанта нужен локальный синтезатор espeak-ng или espeak.")
            self.speech.start(executable,["-v",lang,"-s","125",body])
        self.checkpoint=None
        self.last_checkpoint=0
        self.title=title
        self.heading.setText(title if len(title)<55 else title[:52]+"…")
        self.session=Session(body,POLICIES[1] if mode=="Экзамен" else p.get("policy",POLICIES[0]),exam=mode=="Экзамен")
        self.area.exam=self.session.exam
        self.area.setTextFormat(Qt.RichText)
        self.set_controls(False)
        self.start_button.hide()
        self.board.setVisible(p.get("board",True) and mode not in ("Экзамен","Диктант","Логическая игра"))
        self.finish_button.setEnabled(True)
        self.pause_button.setEnabled(True)
        self.pause_button.setText("Пауза")
        self.area.setFocus()
        self.media.play("start",p)
        self.redraw()
        self.timer.start()

    def set_controls(self,enabled):
        for w in (self.profile,self.mode,self.lang,self.pick,self.start_button,self.menuBar()):
            w.setEnabled(enabled)

    def write(self,text):
        s=self.session
        if not s or s.pause_at is not None:
            return
        mode=self.mode.currentText()
        if self.limit and s.metrics(False)["elapsed"]>=self.limit:
            s.timed_complete=True
            self.finish()
            return
        for c in unicodedata.normalize("NFC",text):
            ok=s.enter(c)
            if ok is None:
                break
            self.board.hit=c
            self.board.ok=ok
            if s.policy!=POLICIES[3]:
                self.media.play("ok" if ok else "error",self.prefs)
            if not ok and mode not in ("Экзамен","Диктант","Логическая игра") and s.policy!=POLICIES[3]:
                if c.isalpha() and s.target is not None and s.pos<len(s.target) and (c.isascii()!=s.target[s.pos].isascii()):
                    self.tip.setText("Проверьте системную раскладку клавиатуры.")
                elif s.needs_fix:
                    self.tip.setText("Нажмите Backspace и исправьте символ.")
            if s.done:
                if self.limit:
                    s.target+=" "+practice(self.lang.currentData(),mode)
                else:
                    self.finish()
                    return
        self.redraw()

    def erase(self):
        if self.session:
            self.session.erase()
            self.redraw()

    def redraw(self):
        s=self.session
        if self.mode.currentText() in ("Диктант","Логическая игра"):
            self.area.setText(html.escape("".join(s.typed[-100:])) or "…")
        else:
            self.area.render_session(s,self.prefs.get("line",False),s.policy==POLICIES[3],self.mode.currentText()=="Программирование")
        self.board.expected=s.target[s.pos:s.pos+1] if s.target else ""
        self.board.update()
        self.tick()

    def tick(self):
        s=self.session
        if not s:
            return
        m=s.metrics(False)
        elapsed=int(m["elapsed"])
        if self.mode.currentText()=="Марафон" and elapsed-self.last_checkpoint>=15:
            try:
                saved=self.store.save(self.uid,self.title,self.lang.currentData(),"Марафон",s,checkpoint=self.checkpoint)
                self.checkpoint=saved["id"]
                self.last_checkpoint=elapsed
            except sqlite3.Error as e:
                self.last_checkpoint=elapsed
                self.auto_pause()
                error(self,e)
                return
        if self.limit and elapsed>=self.limit:
            s.timed_complete=True
            self.finish()
            return
        value=self.limit-elapsed if self.limit else elapsed
        acc="—" if m["first"] is None or s.policy==POLICIES[3] else f"{m['first']:.0f}%"
        race=f"    Соперник: {elapsed*2} зн." if self.mode.currentText()=="Гонка" else ""
        self.stats.setText(f"{value//60:02}:{value%60:02}     {m['net']:.0f} зн/мин     Первая точность  {acc}     Набрано  {s.pos}"+race)
        self.progress.setValue(int(100*elapsed/self.limit) if self.limit else int(100*s.pos/len(s.target)) if s.target else 0)

    def auto_pause(self):
        if self.session and self.session.pause_at is None:
            self.pause()

    def pause(self):
        if not self.session:
            return
        if self.session.pause_at is None:
            self.session.pause()
            self.pause_button.setText("Продолжить")
            self.area.setText("Пауза")
        else:
            self.session.resume()
            self.timer.start()
            self.pause_button.setText("Пауза")
            self.area.setFocus()
            self.redraw()

    def finish(self):
        s=self.session
        if not s:
            return
        self.timer.stop()
        if self.speech.state()!=QProcess.NotRunning:
            self.speech.kill()
        next_id=None
        if self.lesson_index is not None and s.done and (s.metrics()["first"] or 0)>=self.prefs.get("goal",90):
            next_id=min(self.pick.count()-1,self.lesson_index+1)
        try:
            if self.remote_task:
                from .classroom_ui import queue
                m=queue(self)
            else:
                m=self.store.save(self.uid,self.title,self.lang.currentData(),self.mode.currentText(),s,self.assignment,next_id,self.checkpoint)
        except sqlite3.Error as e:
            s.pause()
            self.pause_button.setText("Продолжить")
            error(self,"Результат остаётся в памяти. Освободите место и повторите сохранение. "+str(e))
            return
        network_attempt=self.remote_task is not None
        self.session=None
        if network_attempt:
            self.remote_task=None
            self.mode.setCurrentIndex(0)
            self.mode.removeItem(self.mode.findText("Задания по SSH"))
        self.set_controls(True)
        self.start_button.show()
        self.media.play("time" if s.timed_complete else "finish",self.prefs)
        self.prefs=self.store.settings(self.uid)
        self.board.setVisible(self.prefs.get("board",True))
        self.refresh()
        accuracy=f"{m['first']:.1f}%" if m["first"] is not None else "—"
        self.heading.setText("Занятие завершено")
        self.stats.setText(f"Чистая скорость  {m['net']:.0f} зн/мин     Первая точность  {accuracy}     Ошибки  {m['errors']}     Активное время  {m['active']:.1f} с")
        if s.missed:
            self.tip.setText("Для повторения: "+", ".join(k for k,_ in s.missed.most_common(5))+". Выберите «Работа над ошибками».")
        elif s.done:
            self.tip.setText("Упражнение пройдено. "+("Можно переходить к следующему уроку." if next_id is not None else "Результат сохранён."))

        if network_attempt:
            from .classroom_ui import flush
            try:
                flush(self,self.prefs["class_invite"])
                self.tip.setText("Сервер учителя подтвердил сохранение результата.")
            except (ValueError,OSError,sqlite3.Error) as exc:
                self.tip.setText("Результат в очереди. Подключитесь снова для отправки. "+str(exc))

    def classroom_action(self,action):
        try:
            from . import classroom_ui
        except ImportError:
            return error(self,"Для сетевого класса установите библиотеку Python Paramiko.")
        getattr(classroom_ui,action)(self)

    def editor(self):
        lesson_editor(self,self.store,self.lang.currentData())
        self.refresh()

    def teacher(self):
        school(self,self.store)
        self.profiles(self.uid)

    def new_profile(self):
        name,ok=QInputDialog.getText(self,"Новый профиль","Имя или псевдоним")
        if ok and name.strip():
            try:
                with self.store.db:
                    uid=self.store.db.execute("INSERT INTO users(name) VALUES(?)",(name.strip()[:80],)).lastrowid
                self.profiles(uid)
            except sqlite3.IntegrityError:
                error(self,"Это имя уже используется")

    def music(self):
        if self.media.available and self.media.player.isAvailable():
            self.media.music(self,self.store,self.uid)
        else:
            error(self,"Музыкальный проигрыватель недоступен. Проверьте мультимедийный модуль Qt и системный аудиовыход.")

    def settings(self):
        d=QDialog(self)
        d.setWindowTitle("Настройки тренировки")
        f=QFormLayout(d)
        p=self.prefs
        fields={}
        for k,label,values,default in [
            ("soundpack","Набор эффектов",list(PACKS)+["Свой набор"],"Спокойный"),
            ("policy","Обработка ошибок",POLICIES,POLICIES[0]),("theme","Оформление",["Светлая","Тёмная","Системная","Контрастная"],"Светлая"),
            ("geometry","Клавиатура",["TKL","Полноразмерная","Компактная","ISO"],"TKL"),
            ("method","Постановка пальцев",["Классическая","ЫВАМ — ТОЛД","Своя карта","Только левая","Только правая"],"Классическая")]:
            w=options(values,p.get(k,default))
            fields[k]=w.currentText
            f.addRow(label,w)
        for k,label,lo,hi,default in [("font","Размер текста",16,48,24),("seconds","Длительность спринта, с",15,900,30),
                                     ("goal","Порог перехода, %",1,100,90),("volume","Громкость эффектов, %",0,100,30)]:
            w=number(lo,hi,p.get(k,default))
            fields[k]=w.value
            f.addRow(label,w)
        for k,label,default in [("board","Показывать клавиатуру",True),("letters","Подписи клавиш",True),("line","Одна строка",False),("games","Игровые режимы",True),("sound","Звуковые эффекты",False)]:
            w=QCheckBox(label)
            w.setChecked(p.get(k,default))
            fields[k]=w.isChecked
            f.addRow(w)
        background=[p.get("background","")]
        def background_image():
            path=QFileDialog.getOpenFileName(d,"Фон поля тренировки","","Изображения (*.png *.jpg *.jpeg *.webp)")[0]
            if path:
                background[0]=path
        f.addRow(button("Фон из файла…",background_image),button("Убрать фон",lambda:background.__setitem__(0,"")))
        sound_folder=[p.get("sound_folder","")]
        def choose_sounds():
            path=QFileDialog.getExistingDirectory(d,"Папка с эффектами WAV")
            if path:
                sound_folder[0]=path
        f.addRow(button("Папка своего набора WAV…",choose_sounds))
        mapping=dict(p.get("mapping",{}))
        def bind():
            char,ok=QInputDialog.getText(d,"Своя карта","Клавиша (один символ)")
            if ok and len(char)==1:
                from .board import FINGERS
                finger,ok=QInputDialog.getItem(d,"Назначение","Палец",FINGERS,0,False)
                if ok:
                    mapping[char]=FINGERS.index(finger)
        f.addRow(button("Назначить палец клавише…",bind))
        actions=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        actions.button(QDialogButtonBox.Cancel).setText("Отмена")
        actions.accepted.connect(d.accept)
        actions.rejected.connect(d.reject)
        f.addRow(actions)
        if d.exec_():
            updates={k:get() for k,get in fields.items()}
            updates["background"]=background[0]
            updates["mapping"]=mapping
            updates["sound_folder"]=sound_folder[0]
            self.prefs=self.store.settings(self.uid,updates)
            self.media.restore(self.prefs)
            self.apply_style()
            self.board.update()

    def backup(self):
        path=QFileDialog.getSaveFileName(self,"Резервная копия","keytrainer.sqlite3")[0]
        if path:
            try:
                with sqlite3.connect(path) as dest:
                    self.store.db.backup(dest)
            except sqlite3.Error as e:
                error(self,e)

    def restore(self):
        path=QFileDialog.getOpenFileName(self,"Восстановление","","SQLite (*.sqlite3 *.db)")[0]
        if not path or QMessageBox.question(self,"Восстановление","Заменить все локальные данные выбранной копией?")!=QMessageBox.Yes:
            return
        try:
            src=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
            try:
                schema=lambda db:dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='table'"))
                if schema(src)!=schema(self.store.db) or src.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or not src.execute("SELECT id FROM users LIMIT 1").fetchone():
                    raise ValueError("Несовместимая или повреждённая база")
                src.backup(self.store.db)
            finally:
                src.close()
            self.profiles(1)
        except (ValueError,sqlite3.Error) as e:
            error(self,e)

    def fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def help(self):
        QMessageBox.information(self,"Как заниматься","Выберите профиль, раскладку и урок. Поставьте указательные пальцы на клавиши А и О (F и J). Нажмите «Начать занятие».\n\nТёмная клавиша показывает следующий символ. Номер в углу обозначает палец. Shift нажимайте другой рукой. F8 включает паузу, F11 — полный экран.\n\nСкорость считается по активному времени. После десяти секунд ожидания часы активности останавливаются. Делайте короткие перерывы и расслабляйте кисти.\n\nРезультаты доступны в меню «Обучение». Там же можно создать урок или назначить задание ученику.")

    def closeEvent(self,event):
        if self.session:
            self.finish()
            if self.session:
                event.ignore()
                return
        if self.class_server:
            self.class_server.stop()
        super().closeEvent(event)

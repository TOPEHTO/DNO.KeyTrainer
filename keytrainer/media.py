import time
from pathlib import Path
from PyQt5.QtCore import QUrl
from PyQt5.QtWidgets import QDialog,QFileDialog,QFormLayout,QListWidget,QCheckBox
from .dialogs import button,number
from .pack_sounds import NOTES,PACKS


class Media:
    def __init__(self):
        self.available=False
        self.last=0
        try:
            from PyQt5.QtMultimedia import QMediaPlayer,QMediaPlaylist,QSoundEffect
            self.player=QMediaPlayer()
            self.queue=QMediaPlaylist()
            self.player.setPlaylist(self.queue)
            self.effects={}
            for name in NOTES:
                effect=QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(Path(__file__).resolve().parent/"sounds"/"0"/(name+".wav"))))
                self.effects[name]=effect
            self.available=True
        except (ImportError,RuntimeError):
            pass

    def play(self,name,prefs):
        if not self.available or not prefs.get("sound") or time.monotonic()-self.last<0.07:
            return
        effect=self.effects[name]
        effect.setVolume(prefs.get("volume",30)/100)
        effect.play()
        self.last=time.monotonic()

    def restore(self,prefs):
        if not self.available:
            return
        from PyQt5.QtMultimedia import QMediaContent
        pack=prefs.get("soundpack","Спокойный")
        folder=Path(prefs.get("sound_folder") or ".") if pack=="Свой набор" else Path(__file__).parent/"sounds"/str(list(PACKS).index(pack) if pack in PACKS else 0)
        for event,effect in self.effects.items():
            source=folder/(event+".wav")
            effect.setSource(QUrl.fromLocalFile(str(source.resolve())) if source.is_file() else QUrl())
        self.player.stop()
        self.queue.clear()
        for path in prefs.get("playlist",[]):
            self.queue.addMedia(QMediaContent(QUrl.fromLocalFile(path)))
        self.player.setVolume(prefs.get("music_volume",40))
        self.queue.setPlaybackMode(self.queue.Random if prefs.get("shuffle") else self.queue.Loop if prefs.get("repeat") else self.queue.Sequential)

    def music(self,parent,store,uid):
        prefs=store.settings(uid)
        d=QDialog(parent)
        d.setWindowTitle("Музыка")
        form=QFormLayout(d)
        tracks=QListWidget()
        form.addRow(tracks)
        paths=list(prefs.get("playlist",[]))
        def fill():
            tracks.clear()
            tracks.addItems([Path(p).name for p in paths])
        fill()
        def add():
            paths.extend(QFileDialog.getOpenFileNames(d,"Добавить аудиофайлы")[0])
            self.restore(store.settings(uid,{"playlist":paths}))
            fill()
        def clear():
            paths.clear()
            self.restore(store.settings(uid,{"playlist":[]}))
            fill()
        form.addRow(button("Добавить файлы…",add),button("Очистить список",clear))
        form.addRow(button("Воспроизвести",self.player.play),button("Пауза",self.player.pause))
        form.addRow(button("Предыдущая",self.queue.previous),button("Следующая",self.queue.next))
        tracks.itemDoubleClicked.connect(lambda item:(self.queue.setCurrentIndex(tracks.row(item)),self.player.play()))
        volume=number(0,100,prefs.get("music_volume",40))
        volume.valueChanged.connect(lambda v:(self.player.setVolume(v),store.settings(uid,{"music_volume":v})))
        form.addRow("Громкость музыки",volume)
        for name,key in [("В случайном порядке","shuffle"),("Повтор списка","repeat")]:
            check=QCheckBox(name)
            check.setChecked(prefs.get(key,False))
            check.toggled.connect(lambda v,k=key:self.restore(store.settings(uid,{k:v})))
            form.addRow(check)
        d.exec_()

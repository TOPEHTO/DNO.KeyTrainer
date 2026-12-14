import json
import os
import socket
import sqlite3
import tempfile
import uuid
from pathlib import Path
from PyQt5.QtCore import QThread, Qt
from PyQt5.QtWidgets import (QComboBox,QDialog,QDialogButtonBox,QFileDialog,QFormLayout,
    QLabel,QLineEdit,QMessageBox,QProgressDialog,QPushButton)
from . import classroom
from .dialogs import button,error,number
from .exchange import REQUIRED


class Worker(QThread):
    def __init__(self, operation):
        super().__init__()
        self.operation=operation
        self.failure=None
        self.value=None

    def run(self):
        try:
            self.value=self.operation()
        except Exception as exc:
            self.failure=exc


def remote(parent, cfg, payload):
    worker=Worker(lambda:classroom.request(cfg,payload))
    progress=QProgressDialog("Обмен с сервером класса…","",0,0,parent)
    progress.setWindowTitle("DNO.KeyTrainer · SSH")
    progress.setCancelButton(None)
    progress.setWindowFlag(Qt.WindowCloseButtonHint,False)
    progress.setWindowModality(Qt.ApplicationModal)
    worker.finished.connect(progress.accept)
    worker.start()
    progress.exec_()
    worker.wait()
    if worker.failure:
        raise worker.failure
    return worker.value


def server_dialog(parent):
    db=parent.store.db
    d=QDialog(parent)
    d.setWindowTitle("Сервер класса по SSH")
    form=QFormLayout(d)
    active=parent.class_server
    port=number(1024,65535,active.server_address[1] if active else parent.config.value("class_port",2222,type=int))
    # На некоторых дистрибутивах имя машины разрешается в 127.0.1.1.
    try:
        ips=socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        ips=[]
    address=QLineEdit(parent.config.value("class_address","") or next((ip for ip in ips if not ip.startswith("127.")),socket.gethostname()))
    form.addRow("Адрес учителя для учеников",address)
    form.addRow("Порт SSH",port)
    status=QLabel()
    form.addRow(status)
    toggle=QPushButton()
    form.addRow(toggle)
    pupil=QComboBox()
    for row in parent.store.users():
        pupil.addItem(row["name"],row["id"])
    form.addRow("Ученик",pupil)
    def refresh():
        on=parent.class_server is not None
        status.setText("Сервер работает до закрытия приложения." if on else "Сервер остановлен.")
        toggle.setText("Остановить сервер" if on else "Запустить сервер")
        port.setEnabled(not on)
        issue.setEnabled(on)
    def switch():
        try:
            if parent.class_server:
                parent.class_server.stop()
                parent.class_server=None
            else:
                path=db.execute("PRAGMA database_list").fetchone()[2]
                if not path:
                    raise ValueError("Для сервера нужна база данных на диске")
                key=classroom.host_key(Path(path).parent)
                server=classroom.ClassroomServer(("0.0.0.0",port.value()),path,key)
                server.start()
                parent.class_server=server
                parent.config.setValue("class_port",port.value())
            refresh()
        except (OSError,ValueError) as exc:
            error(d,str(exc))
    toggle.clicked.connect(switch)
    def invitation():
        host=address.text().strip()
        if not host or len(host)>255:
            return error(d,"Введите IP-адрес или сетевое имя компьютера учителя")
        path=QFileDialog.getSaveFileName(d,"Личное приглашение ученика","приглашение.keyclass","Приглашения (*.keyclass)")[0]
        if not path:
            return
        try:
            with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=Path(path).parent,delete=False) as f:
                try:
                    # Ключ ученика меняется лишь после успешной записи файла.
                    with db:
                        cfg=classroom.invite(db,pupil.currentData(),host,port.value(),parent.class_server.key)
                        json.dump(cfg,f)
                        f.flush()
                        os.replace(f.name,path)
                finally:
                    Path(f.name).unlink(missing_ok=True)
            parent.config.setValue("class_address",host)
            QMessageBox.information(d,"Приглашение готово","Передайте файл только выбранному ученику. Он даёт доступ к его заданиям. Старое приглашение этого ученика заменено.")
        except (OSError,sqlite3.Error) as exc:
            error(d,str(exc))
    def revoke():
        if QMessageBox.question(d,"Отозвать доступ","Отозвать текущее приглашение выбранного ученика?")==QMessageBox.Yes:
            with db:
                db.execute("UPDATE classroom_accounts SET digest='' WHERE uid=?",(pupil.currentData(),))
            status.setText("Приглашение ученика отозвано.")
    issue=button("Сохранить личное приглашение…",invitation)
    form.addRow(issue,button("Отозвать доступ",revoke))
    form.addRow(button("Назначить задания и открыть ведомость…",lambda:(parent.teacher(),d.accept())))
    refresh()
    d.exec_()


def flush(parent,cfg):
    db=parent.store.db
    pending=db.execute("""SELECT attempt,payload FROM classroom_outbox
        WHERE uid=? AND server_key=? AND identity=? ORDER BY rowid""",
        (parent.uid,cfg["key"],cfg["identity"])).fetchall()
    for row in pending:
        reply=remote(parent,cfg,json.loads(row["payload"]))
        if reply.get("saved") is not True:
            raise ValueError("Сервер не подтвердил запись")
        with db:
            db.execute("DELETE FROM classroom_outbox WHERE attempt=?",(row["attempt"],))


def queue(parent):
    cfg=parent.prefs["class_invite"]
    metrics=parent.session.metrics()
    payload={"op":"submit","attempt":parent.remote_attempt,"assignment":parent.remote_task["id"],
             "metrics":{k:metrics[k] for k in REQUIRED},"layout":parent.lang.currentData()}
    with parent.store.db:
        parent.store.db.execute("""INSERT OR IGNORE INTO classroom_outbox
            (attempt,uid,server_key,identity,payload) VALUES(?,?,?,?,?)""",
            (parent.remote_attempt,parent.uid,cfg["key"],cfg["identity"],json.dumps(payload)))
    return metrics


def join(parent):
    cfg=parent.prefs.get("class_invite")
    d=QDialog(parent)
    d.setWindowTitle("Подключение к классу по SSH")
    f=QFormLayout(d)
    info=QLabel()
    info.setTextFormat(Qt.PlainText)
    def update():
        info.setText(f'{cfg["host"]} · порт {cfg["port"]}' if cfg else "Выберите личное приглашение от учителя.")
        connect.setEnabled(bool(cfg))
    def select():
        nonlocal cfg
        path=QFileDialog.getOpenFileName(d,"Открыть приглашение","","Приглашения (*.keyclass);;Все файлы (*)")[0]
        if path:
            try:
                with open(path,"rb") as stream:
                    raw=stream.read(8193)
                if len(raw)>8192:
                    raise ValueError("Файл приглашения слишком большой")
                cfg=classroom.validate_invite(json.loads(raw))
                update()
            except (ValueError,OSError) as exc:
                error(d,str(exc))
    f.addRow(info)
    f.addRow(button("Выбрать приглашение…",select))
    connect=button("Подключиться и получить задания",d.accept)
    f.addRow(connect)
    update()
    if not d.exec_():
        return
    try:
        listing=remote(parent,cfg,{"op":"list"})
        parent.prefs=parent.store.settings(parent.uid,{"class_invite":cfg})
        flush(parent,cfg)
        tasks=remote(parent,cfg,{"op":"list"})["tasks"] if listing["tasks"] else []
        if not tasks:
            QMessageBox.information(parent,"Класс","Вы подключены. Открытых заданий пока нет.")
            return
        choose=QDialog(parent)
        choose.setWindowTitle("Задания учителя по SSH")
        form=QFormLayout(choose)
        pick=QComboBox()
        for t in tasks:
            pick.addItem(f'{t["title"]} · порог {t["goal"]:g}%',t["id"])
        form.addRow("Задание",pick)
        form.addRow(button("Начать занятие",choose.accept))
        if choose.exec_():
            task=remote(parent,cfg,{"op":"open","assignment":pick.currentData()})["task"]
            begin_task(parent,task)
    except (OSError,ValueError,sqlite3.Error) as exc:
        error(parent,str(exc))


def begin_task(parent,task):
    parent.remote_task=task
    parent.remote_attempt=uuid.uuid4().hex
    if parent.mode.findText(classroom.MODE)<0:
        parent.mode.addItem(classroom.MODE)
    parent.mode.setCurrentText(classroom.MODE)
    parent.begin()

import json
import sqlite3
from pathlib import Path
from PyQt5.QtWidgets import QDialog,QFormLayout,QLineEdit,QMessageBox,QFileDialog,QInputDialog
from .dialogs import button,error,read_file


def manage(parent):
    store,uid=parent.store,parent.uid
    d=QDialog(parent)
    d.setWindowTitle("Профиль пользователя")
    f=QFormLayout(d)
    u=store.db.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    name=QLineEdit(u["name"])
    group=QLineEdit(u["class"])
    f.addRow("Имя",name)
    f.addRow("Класс",group)
    def save():
        n=name.text().strip()
        if not 0<len(n)<=80:
            return error(d,"Введите имя длиной до 80 символов")
        try:
            with store.db:
                store.db.execute("UPDATE users SET name=?,class=? WHERE id=?",(n,group.text(),uid))
            d.accept()
        except sqlite3.Error as e:
            error(d,e)
    def remove():
        if len(store.users())<2:
            return error(d,"Создайте ещё один профиль перед удалением текущего")
        if QMessageBox.question(d,"Удаление профиля","Удалить профиль вместе с его результатами и заданиями?")==QMessageBox.Yes:
            with store.db:
                store.db.execute("DELETE FROM assignments WHERE uid=?",(uid,))
                store.db.execute("DELETE FROM sessions WHERE uid=?",(uid,))
                store.db.execute("DELETE FROM users WHERE id=?",(uid,))
            d.accept()
    f.addRow(button("Сохранить",save),button("Удалить профиль",remove))
    d.exec_()
    parent.profiles(uid)

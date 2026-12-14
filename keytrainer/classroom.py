"""Протокол класса: один запрос JSON в отдельном SSH-канале."""
import base64
import hashlib
import hmac
import json
import math
import os
import secrets
import socket
import socketserver
import sqlite3
import struct
import threading
import uuid
from contextlib import closing
from pathlib import Path

import paramiko

from .exchange import REQUIRED

COMMAND = b"dno-keytrainer-class-v1"
MAX_PACKET = 4 * 1024 * 1024
MODE = "Задания по SSH"


def fingerprint(key):
    return base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode("ascii")


def host_key(folder):
    path = Path(folder) / "classroom_host_rsa"
    if not path.exists():
        key = paramiko.RSAKey.generate(3072)
        # Публикуем готовый ключ атомарно, включая одновременный старт двух окон.
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as tmp:
            try:
                key.write_private_key(tmp)
                tmp.flush()
                try:
                    os.link(tmp.name, path)
                except FileExistsError:
                    pass
            finally:
                os.unlink(tmp.name)
    return paramiko.RSAKey.from_private_key_file(str(path))


def invite(db, uid, host, port, key):
    identity = db.execute("SELECT identity FROM classroom_accounts WHERE uid=?", (uid,)).fetchone()
    identity = identity[0] if identity else uuid.uuid4().hex
    token = secrets.token_urlsafe(32)
    db.execute("""INSERT INTO classroom_accounts(uid,identity,digest) VALUES(?,?,?)
                      ON CONFLICT(uid) DO UPDATE SET digest=excluded.digest""",
                   (uid, identity, hashlib.sha256(token.encode()).hexdigest()))
    return dict(version=1, host=host, port=port, identity=identity, token=token, key=fingerprint(key))


def validate_invite(obj):
    if not isinstance(obj, dict) or obj.get("version") != 1:
        raise ValueError("Неизвестный формат приглашения")
    if not all(isinstance(obj.get(k),str) and 0<len(obj[k])<=255 for k in ("host","identity","token","key")):
        raise ValueError("Приглашение повреждено")
    if type(obj.get("port")) is not int or not 1<=obj["port"]<=65535:
        raise ValueError("Неверный порт в приглашении")
    return {k:obj[k] for k in ("version","host","port","identity","token","key")}


def _send(channel, obj):
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode()
    if len(data)>MAX_PACKET:
        raise ValueError("Сообщение превышает допустимый размер")
    channel.sendall(struct.pack("!I",len(data))+data)


def _receive(channel):
    def read(count):
        buf=bytearray()
        while len(buf)<count:
            chunk=channel.recv(min(65536,count-len(buf)))
            if not chunk:
                raise EOFError("Соединение прервано")
            buf.extend(chunk)
        return buf
    length=struct.unpack("!I",read(4))[0]
    if not 0<length<=MAX_PACKET:
        raise ValueError("Недопустимый размер сообщения")
    obj=json.loads(read(length))
    if not isinstance(obj,dict):
        raise ValueError("Ожидался объект")
    return obj


def request(invitation, payload):
    cfg=validate_invite(invitation)
    try:
        with socket.create_connection((cfg["host"],cfg["port"]),timeout=6) as connection:
            with paramiko.Transport(connection) as transport:
                transport.start_client(timeout=8)
                if not hmac.compare_digest(fingerprint(transport.get_remote_server_key()),cfg["key"]):
                    raise ValueError("Ключ сервера отличается от приглашения. Получите новое приглашение у учителя.")
                transport.auth_timeout=6
                transport.auth_password(cfg["identity"],cfg["token"],fallback=False)
                with transport.open_session(timeout=8) as channel:
                    channel.settimeout(10)
                    channel.exec_command(COMMAND)
                    _send(channel,payload)
                    result=_receive(channel)
        if "error" in result:
            raise ValueError(result["error"])
        return result
    except paramiko.AuthenticationException as e:
        raise ValueError("Приглашение отозвано или заменено учителем") from e
    except (OSError,paramiko.SSHException,EOFError) as e:
        raise ValueError("Нет связи с сервером класса. Проверьте адрес, порт и запуск сервера.") from e


class Access(paramiko.ServerInterface):
    def __init__(self, path):
        self.path=path
        self.uid=None
        self.digest=None
        self.ready=threading.Event()

    def get_allowed_auths(self,username):
        return "password"

    def check_auth_password(self,username,password):
        digest=hashlib.sha256(password.encode()).hexdigest()
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT uid,digest FROM classroom_accounts WHERE identity=?",(username,)).fetchone()
        if row and hmac.compare_digest(row[1],digest):
            self.uid,self.digest=row
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_channel_request(self,kind,chanid):
        return paramiko.OPEN_SUCCEEDED if kind=="session" and chanid==0 else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_exec_request(self,channel,command):
        if command!=COMMAND:
            return False
        self.ready.set()
        return True


def handle_request(db,uid,digest,obj):
    if obj.get("op")=="submit":
        db.execute("BEGIN IMMEDIATE")
    if not db.execute("SELECT 1 FROM classroom_accounts WHERE uid=? AND digest=?",(uid,digest)).fetchone():
        raise ValueError("Приглашение отозвано")
    if obj.get("op")=="list":
        rows=db.execute("SELECT id,title,goal FROM assignments WHERE uid=? AND done=0 ORDER BY id",(uid,))
        return {"tasks":[dict(r) for r in rows]}
    aid=obj.get("assignment")
    if type(aid) is not int or not 0<aid<2**63:
        raise ValueError("Некорректный номер задания")
    task=db.execute("SELECT * FROM assignments WHERE id=? AND uid=?",(aid,uid)).fetchone()
    if not task:
        raise ValueError("Задание недоступно")
    if obj.get("op")=="open" and not task["done"]:
        return {"task":dict(id=aid,title=task["title"],body=task["body"],goal=task["goal"])}
    if obj.get("op")!="submit":
        raise ValueError("Задание недоступно")
    attempt=uuid.UUID(obj["attempt"]).hex
    previous=db.execute("SELECT assignment FROM classroom_receipts WHERE uid=? AND attempt=?",(uid,attempt)).fetchone()
    if previous:
        if previous[0]!=aid:
            raise ValueError("Попытка относится к другому заданию")
        return {"saved":True}
    m=obj["metrics"]
    if not isinstance(m,dict) or obj.get("layout") not in ("ru","en"):
        raise ValueError("Некорректный результат")
    metrics={}
    for k in REQUIRED:
        v=m[k]
        if k=="completed":
            valid=type(v) is bool
        elif k in ("first","accuracy") and v is None:
            valid=True
        else:
            valid=type(v) in (int,float) and 0<=v<=1e12 and math.isfinite(v)
            if valid and k in ("first","accuracy"):
                valid=v<=100
        if not valid:
            raise ValueError("Некорректный показатель")
        metrics[k]=v
    db.execute("""INSERT INTO sessions(uid,title,layout,mode,metrics,missed,ngrams)
                  VALUES(?,?,?,?,?,'{}','{}')""",(uid,task["title"],obj["layout"],MODE,json.dumps(metrics)))
    if metrics["completed"] and metrics["first"] is not None and metrics["first"]>=task["goal"]:
        db.execute("UPDATE assignments SET done=1 WHERE id=? AND uid=?",(aid,uid))
    db.execute("INSERT INTO classroom_receipts VALUES(?,?,?)",(uid,attempt,aid))
    return {"saved":True}


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        with paramiko.Transport(self.request) as transport:
            transport.add_server_key(self.server.key)
            access=Access(self.server.path)
            try:
                started=threading.Event()
                transport.start_server(event=started,server=access)
                if not started.wait(8):
                    return
                channel=transport.accept(10)
                if channel is None or not access.ready.wait(5):
                    return
                with channel, closing(sqlite3.connect(self.server.path,timeout=6)) as db:
                    channel.settimeout(10)
                    db.row_factory=sqlite3.Row
                    db.execute("PRAGMA foreign_keys=ON")
                    try:
                        with db:
                            result=handle_request(db,access.uid,access.digest,_receive(channel))
                    except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
                        result={"error":"Сервер отклонил запрос. Проверьте приглашение и доступность задания."}
                    except sqlite3.Error:
                        result={"error":"Сервер не смог сохранить или прочитать данные. Повторите позднее."}
                    _send(channel,result)
                    channel.shutdown_write()
                    # Дождаться чтения ответа клиентом до закрытия SSH-транспорта.
                    channel.recv(1)
            except (OSError,EOFError,paramiko.SSHException):
                pass


class ClassroomServer(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True

    def __init__(self, address, path, key):
        self.path,self.key=path,key
        self.slots=threading.BoundedSemaphore(40)
        self.active=set()
        self.lock=threading.Lock()
        super().__init__(address,Handler)

    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        with self.lock:
            self.active.add(request)
        super().process_request(request,address)

    def process_request_thread(self,request,address):
        try:
            super().process_request_thread(request,address)
        finally:
            with self.lock:
                self.active.discard(request)
            self.slots.release()

    def start(self):
        threading.Thread(target=self.serve_forever,kwargs={"poll_interval":.1},daemon=True).start()

    def stop(self):
        self.shutdown()
        self.server_close()
        with self.lock:
            for conn in self.active:
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

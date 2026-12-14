import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from PyQt5.QtWidgets import QApplication
from keytrainer import classroom
from keytrainer.app import Window
from keytrainer.classroom_ui import begin_task,flush
from keytrainer.data import Store
from keytrainer.engine import Session
from keytrainer.exchange import REQUIRED


class ClassroomIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.folder=tempfile.TemporaryDirectory()
        cls.key=classroom.host_key(cls.folder.name)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"teacher.db"
        self.teacher=Store(self.path)
        self.addCleanup(self.teacher.db.close)
        db=self.teacher.db
        self.server=classroom.ClassroomServer(("127.0.0.1",0),self.path,self.key)
        self.server.start()
        self.addCleanup(self.server.stop)
        with db:
            db.execute("INSERT INTO users(name) VALUES('Второй')")
            db.executemany("INSERT INTO assignments(uid,title,body,goal) VALUES(?,?,?,?)",
                            [(1,"Первое","кот",90),(2,"Второе","мир",95)])
            self.inv=classroom.invite(db,1,*self.server.server_address,self.key)
            self.other=classroom.invite(db,2,*self.server.server_address,self.key)

    def payload(self):
        s=Session("кот")
        for c in "кот":
            s.enter(c)
        m=s.metrics()
        return {"op":"submit","attempt":uuid.uuid4().hex,"assignment":1,"layout":"ru",
                "metrics":{k:m[k] for k in REQUIRED}}

    def test_class_and_concurrent_retry(self):
        tasks=classroom.request(self.inv,{"op":"list"})["tasks"]
        self.assertEqual([t["id"] for t in tasks],[1])
        task=classroom.request(self.inv,{"op":"open","assignment":1})["task"]
        self.assertEqual(task["body"],"кот")
        payload=self.payload()
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:classroom.request(self.inv,payload),range(2)))
        self.assertTrue(all(r["saved"] for r in results))
        self.assertEqual(classroom.request(self.inv,{"op":"list"})["tasks"],[])
        self.assertEqual(len(self.teacher.history(1)),1)
        self.assertEqual(self.teacher.history(1)[0]["metrics"]["first"],100)
        self.assertEqual(self.teacher.history(2),[])

    def test_identity_and_pin(self):
        with self.assertRaises(ValueError):
            classroom.request(self.other,self.payload())
        with self.assertRaises(ValueError):
            classroom.request(dict(self.inv,key="A"*44),{"op":"list"})
        with self.teacher.db:
            self.teacher.db.execute("UPDATE classroom_accounts SET digest='' WHERE uid=1")
        with self.assertRaises(ValueError):
            classroom.request(self.inv,{"op":"list"})
        self.assertEqual(self.teacher.history(),[])

    def test_partial_and_low_accuracy(self):
        payload=self.payload()
        payload["metrics"]["first"]=50
        classroom.request(self.inv,payload)
        payload["attempt"]=uuid.uuid4().hex
        payload["metrics"].update(first=100,completed=False)
        classroom.request(self.inv,payload)
        self.assertEqual(len(classroom.request(self.inv,{"op":"list"})["tasks"]),1)
        self.assertEqual(len(self.teacher.history()),2)

    def test_student_window_queue_restart_and_delivery(self):
        path=Path(self.tmp.name)/"student.db"
        student=Store(path)
        w=Window(student)
        w.prefs=student.settings(w.uid,{"class_invite":self.inv})
        task=classroom.request(self.inv,{"op":"open","assignment":1})["task"]
        begin_task(w,task)
        with patch("keytrainer.classroom_ui.remote",side_effect=ValueError("Сеть недоступна")):
            w.write("кот")
        self.assertIn("очереди",w.tip.text())
        w.close()
        student.db.close()
        reopened=Store(path)
        w=Window(reopened)
        flush(w,w.prefs["class_invite"])
        self.assertEqual(reopened.db.execute("SELECT count(*) FROM classroom_outbox").fetchone()[0],0)
        self.assertEqual(len(self.teacher.history(1)),1)
        w.close()
        reopened.db.close()

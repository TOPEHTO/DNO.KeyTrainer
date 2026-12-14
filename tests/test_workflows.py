import tempfile
import unittest
from pathlib import Path
from keytrainer.engine import Session
from keytrainer.data import Store
from keytrainer.exchange import import_report
from keytrainer.adaptive import weighted_text


class Workflows(unittest.TestCase):
    def test_report_transfer(self):
        source=Store(":memory:")
        s=Session("а")
        s.enter("а")
        source.save(1,"Буква","ru","Уроки",s)
        dest=Store(":memory:")
        self.assertEqual(import_report(dest,source.history()),1)
        self.assertEqual(import_report(dest,source.history()),0)
        self.assertEqual(len(dest.history()),1)
        other=Store(":memory:")
        with self.assertRaises(ValueError):
            import_report(other,source.history()+[{}])
        self.assertEqual(other.history(),[])

    def test_checkpoint(self):
        db=Store(":memory:")
        s=Session("аб")
        s.enter("а")
        first=db.save(1,"Темп","ru","Марафон",s)["id"]
        s.enter("б")
        db.save(1,"Темп","ru","Марафон",s,checkpoint=first)
        self.assertEqual(len(db.history()),1)
        self.assertTrue(db.history()[0]["metrics"]["completed"])

    def test_reopen_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"data"
            db=Store(path)
            db.settings(1,{"theme":"Тёмная"})
            db.db.execute("PRAGMA user_version=1")
            db.db.close()
            db=Store(path)
            self.assertEqual(db.settings(1)["theme"],"Тёмная")
            self.assertEqual(db.db.execute("PRAGMA user_version").fetchone()[0],3)

    def test_adaptive(self):
        s=Session("ёжик")
        for c in "еёжик":
            s.enter(c)
        db=Store(":memory:")
        db.save(1,"Текст","ru","Уроки",s)
        samples=db.history()[0]["metrics"]["samples"]
        self.assertEqual(samples["ё"]["errors"],1)
        self.assertEqual(samples["ёжи"]["count"],1)
        self.assertEqual(len(weighted_text("ru",db.history()).split()),20)

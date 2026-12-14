import csv
import tempfile
import unittest
from pathlib import Path
from keytrainer.data import Store
from keytrainer.school_csv import import_roster, write_csv


class SchoolCSV(unittest.TestCase):
    def test_roster(self):
        store = Store(":memory:")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"class.csv"
            write_csv(path)
            text = path.read_text(encoding="utf-8-sig")
            self.assertEqual(text, "name,class\n")
            import_roster(store.db, text+"Лёша,5А\n")
            import_roster(store.db, "name;class\nЛёша;5Б")
            import_roster(store.db, "Анна\nМиша", "5Б")
            with self.assertRaises(ValueError):
                import_roster(store.db, text+"Иван,6А\nПётр")
            self.assertEqual([u["name"] for u in store.users() if u["class"]=="5Б"],["Анна","Лёша","Миша"])
            self.assertEqual(len(store.users()),4)

    def test_results(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"results.csv"
            write_csv(path,[dict(name="=1", stamp="2026", title="Ёж, кот",metrics=dict(net=100,first=95,errors=1))])
            with path.open(encoding="utf-8-sig") as f:
                self.assertEqual(list(csv.reader(f))[1], ["'=1","2026","Ёж, кот","100.0","95.0","1"])

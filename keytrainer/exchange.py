"""Перенос ведомости между автономными компьютерами."""
import hashlib
import json
import math
from datetime import datetime
from .content import LAYOUTS

REQUIRED=("net","gross","first","accuracy","errors","elapsed","active","median_ms","variation","completed")


def import_report(store,rows):
    if not isinstance(rows,list) or len(rows)>10000:
        raise ValueError("Ожидается JSON-ведомость до 10 000 занятий")
    inserted=0
    with store.db:
        for row in rows:
            if not isinstance(row,dict):
                raise ValueError("Некорректная строка отчёта")
            for k,n in (("name",80),("mode",80),("title",500),("stamp",30)):
                if not isinstance(row.get(k),str) or not 0<len(row[k])<=n:
                    raise ValueError("Отсутствует поле "+k)
            datetime.strptime(row["stamp"],"%Y-%m-%d %H:%M:%S")
            m=row.get("metrics")
            if row.get("layout") not in LAYOUTS or not isinstance(m,dict):
                raise ValueError("Неизвестная раскладка или формат метрик")
            for k in REQUIRED:
                if k in ("first","accuracy") and k in m and m[k] is None:
                    continue
                if not isinstance(m.get(k),(int,float)) or not math.isfinite(m[k]) or m[k]<0:
                    raise ValueError("Некорректная метрика "+k)
            for k in ("missed","ngrams"):
                if not isinstance(row.get(k),dict) or not all(isinstance(v,int) and v>=0 for v in row[k].values()):
                    raise ValueError("Некорректная статистика ошибок")
            # Храним только проверенные агрегаты. Исходный текст сюда не входит.
            metrics={k:m[k] for k in REQUIRED}
            digest=hashlib.sha256(json.dumps([row[k] for k in ("name","stamp","title","mode","layout")]+[metrics],sort_keys=True).encode()).hexdigest()
            if not store.db.execute("INSERT OR IGNORE INTO imports VALUES(?)",(digest,)).rowcount:
                continue
            store.db.execute("INSERT OR IGNORE INTO users(name) VALUES(?)",(row["name"],))
            uid=store.db.execute("SELECT id FROM users WHERE name=?",(row["name"],)).fetchone()[0]
            store.db.execute("INSERT INTO sessions(uid,stamp,title,layout,mode,metrics,missed,ngrams) VALUES(?,?,?,?,?,?,?,?)",
                             (uid,row["stamp"],row["title"],row["layout"],row["mode"],json.dumps(metrics),json.dumps(row["missed"]),json.dumps(row["ngrams"])))
            inserted+=1
    return inserted

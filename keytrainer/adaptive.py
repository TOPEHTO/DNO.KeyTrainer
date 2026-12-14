"""Накопительная статистика ожидаемых символов. Введённый текст не сохраняется."""
import math
import random
import statistics
from collections import defaultdict
from datetime import date
from .content import MATERIAL


class Samples:
    def __init__(self):
        self.count=0
        self.errors=0
        self.total=0
        self.n=0
        self.squared=0
        self.recent=[]

    def add(self,ok,gap):
        self.count+=1
        self.errors+=not ok
        if 0<gap<=10:
            self.n+=1
            self.total+=gap
            self.squared+=gap**2
            self.recent.append(round(gap,3))
            if len(self.recent)>63:
                self.recent.pop(0)

    def summary(self):
        mean=self.total/self.n if self.n else 0
        half=len(self.recent)//2
        change=(statistics.mean(self.recent[half:])-statistics.mean(self.recent[:half])) if half else 0
        return {"count":self.count,"errors":self.errors,"mean":mean,"median":statistics.median(self.recent) if self.recent else 0,
                "deviation":math.sqrt(max(0,self.squared/self.n-mean**2)) if self.n else 0,"change":change}


def record(session,i,ok,gap):
    if session.target is None:
        return
    for size in (1,2,3):
        if i+1>=size:
            unit=session.target[i+1-size:i+1]
            if unit not in session.samples:
                session.samples[unit]=Samples()
            session.samples[unit].add(ok,gap)


def weighted_text(layout,history):
    scores=defaultdict(float)
    today=date.today()
    for r in history[-40:]:
        if r["layout"]!=layout:
            continue
        age=(today-date.fromisoformat(r["stamp"][:10])).days
        for unit,m in r["metrics"].get("samples",{}).items():
            difficulty=4*m["errors"]/m["count"]+min(2,m["median"])+max(0,m["change"])
            scores[unit]=.6*scores[unit]+difficulty+min(.7,max(0,age)/14)
    words=list(dict.fromkeys(w for stage in MATERIAL[layout][5:] for part in stage.split("|") for w in part.split()))
    def weight(w):
        return 1+sum(scores[w[i:i+n]] for i in range(len(w)) for n in (1,2,3) if i+n<=len(w))/len(w)
    return " ".join(random.choices(words,weights=[weight(w) for w in words],k=20))

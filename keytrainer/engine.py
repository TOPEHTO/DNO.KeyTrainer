"""Локальный движок. Позиции считаются в нормализованных символах Unicode."""
import statistics
import time
import unicodedata
from collections import Counter
from .adaptive import record

POLICIES = ("До верного символа", "Продолжать", "Исправлять Backspace", "Проверить в конце")


class Session:
    def __init__(self, target, policy=POLICIES[0], clock=time.monotonic, exam=False):
        self.target = unicodedata.normalize("NFC", target) if target is not None else None
        self.policy = policy
        self.exam = exam
        self.timed_complete = False
        self.clock = clock
        self.start = self.last = clock()
        self.pause_at = None
        self.pauses = self.idle = 0.0
        self.typed = []
        self.first = {}
        self.first_correct = 0
        self.attempts = self.errors = self.fixes = self.backspaces = 0
        self.intervals = []
        self.missed = Counter()
        self.ngrams = Counter()
        self.samples = {}
        self.wrong = 0

    @property
    def pos(self):
        return len(self.typed)

    @property
    def done(self):
        return self.target is not None and self.pos == len(self.target) and not self.needs_fix

    @property
    def needs_fix(self):
        return bool(self.typed and self.policy == POLICIES[2] and self.target is not None
                    and self.typed[-1] != self.target[self.pos - 1])

    def pause(self):
        if self.pause_at is None:
            self.pause_at = self.clock()

    def resume(self):
        if self.pause_at is not None:
            delay = self.clock() - self.pause_at
            self.pauses += delay
            self.last += delay
            self.pause_at = None

    def _tick(self):
        now = self.clock()
        gap = max(0, now - self.last)
        self.idle += max(0, gap - 10)
        self.last = now
        return gap

    def enter(self, char):
        if self.pause_at is not None or self.done or self.needs_fix:
            return None
        gap = self._tick()
        if self.attempts and 0 < gap <= 10:
            self.intervals.append(gap)
        self.attempts += 1
        i = self.pos
        ok = self.target is None or char == self.target[i]
        if self.target is not None:
            if i not in self.first:
                self.first[i] = ok
                self.first_correct += int(ok)
            record(self,i,ok,gap)
        if not ok:
            self.errors += 1
            self.missed[self.target[i]] += 1
            for size in (2, 3):
                if i + 1 >= size:
                    self.ngrams[self.target[i+1-size:i+1]] += 1
        if ok or self.policy != POLICIES[0]:
            self.typed.append(char)
            self.wrong += int(not ok)
        return ok

    def erase(self):
        if self.exam or self.pause_at is not None:
            return
        self._tick()
        self.backspaces += 1
        if self.typed:
            char = self.typed.pop()
            if self.target is not None and char != self.target[self.pos]:
                self.fixes += 1
                self.wrong -= 1

    def metrics(self, full=True):
        now = self.clock()
        end = self.pause_at if self.pause_at is not None else now
        wall = now - self.start
        elapsed = max(0, end - self.start - self.pauses)
        idle = self.idle + max(0, end - self.last - 10)
        active = max(0, elapsed - idle)
        expected = self.target is not None
        wrong = self.wrong
        correct = self.pos - wrong
        factor = 60 / active if active > 0 else 0
        avg = statistics.mean(self.intervals) if full and self.intervals else 0
        return dict(wall=wall, elapsed=elapsed, active=active, idle=idle, pauses=wall-elapsed,
                    attempts=self.attempts, correct=correct, gross=self.attempts*factor, net=correct*factor,
                    wpm=correct*factor/5, errors=self.errors, fixes=self.fixes, remaining_errors=wrong,
                    backspaces=self.backspaces, first=100*self.first_correct/len(self.first) if self.first else None,
                    accuracy=100*correct/self.pos if expected and self.pos else None,
                    mean_ms=1000*avg, median_ms=1000*statistics.median(self.intervals) if avg else 0,
                    variation=statistics.pstdev(self.intervals)/avg if avg else 0, completed=self.done or self.timed_complete)

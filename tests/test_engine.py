import unittest
from keytrainer.engine import Session,POLICIES
from keytrainer.content import LAYOUTS,course
from keytrainer.data import Store


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.s=Session("ab",POLICIES[1],lambda:self.now)

    def test_rates_and_reactions(self):
        s=self.s
        self.now=1
        s.enter("x")
        self.now=2
        s.erase()
        self.now=3
        s.enter("a")
        self.now=6
        s.enter("b")
        m=s.metrics()
        for k,v in dict(net=20,gross=30,wpm=4,attempts=3,correct=2,first=50,accuracy=100,errors=1,
                        remaining_errors=0,fixes=1,backspaces=1,active=6,elapsed=6,idle=0,pauses=0,
                        median_ms=2000,mean_ms=2000,variation=0.5,wall=6,completed=True).items():
            with self.subTest(metric=k):
                self.assertEqual(m[k],v)

    def test_pause_and_idle(self):
        self.now=15
        self.s.pause()
        self.now=30
        self.assertIsNone(self.s.enter("a"))
        self.s.resume()
        self.now=32
        self.s.enter("a")
        m=self.s.metrics()
        self.assertEqual((m["pauses"],m["idle"],m["active"],m["elapsed"]),(15,7,10,17))

    def test_required_backspace_at_end(self):
        s=Session("ё",POLICIES[2])
        self.assertFalse(s.enter("я"))
        self.assertFalse(s.done)
        self.assertIsNone(s.enter("ё"))
        s.erase()
        self.assertTrue(s.enter("ё"))
        self.assertTrue(s.done)

    def test_block(self):
        s=Session("я")
        self.assertFalse(s.enter("a"))
        self.assertEqual(s.pos,0)
        s.enter("я")
        self.assertEqual(s.metrics()["first"],0)

    def test_exam(self):
        s=Session("аб",POLICIES[1],exam=True)
        s.enter("ц")
        s.erase()
        self.assertEqual(s.pos,1)
        self.assertEqual(s.metrics()["remaining_errors"],1)

    def test_free(self):
        s=Session(None)
        s.enter("ю")
        self.assertIsNone(s.metrics()["first"])
        self.assertIsNone(s.metrics()["accuracy"])
        self.assertFalse(s.done)

    def test_layouts_and_content(self):
        for l in LAYOUTS.values():
            self.assertEqual([len(x) for x in l["rows"]],[len(x) for x in l["shift"]])
        for lang in ("ru","en"):
            self.assertGreaterEqual(len({text for _,text,_ in course(lang)}),150)

    def test_school_and_profiles(self):
        db=Store(":memory:")
        db.db.execute("INSERT INTO users(name) VALUES('Друг')")
        db.db.execute("INSERT INTO assignments(uid,title,body,goal) VALUES(1,'Контроль','ab',95)")
        for char in "ab":
            self.s.enter(char)
        db.save(1,"Урок","ru","Уроки",self.s,1,3)
        self.assertEqual(db.db.execute("SELECT done FROM assignments").fetchone()[0],1)
        self.assertEqual(db.settings(1)["next_id"],3)
        self.assertEqual(db.history(2),[])
        self.assertEqual(len(db.history(1)),1)

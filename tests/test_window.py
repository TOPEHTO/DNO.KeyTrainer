import unittest
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QInputMethodEvent,QKeyEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from keytrainer.app import Window
from keytrainer.data import Store


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=Window(Store(":memory:"))
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.close()

    def test_supported_layouts_and_old_profile(self):
        w = self.w
        self.assertEqual([w.lang.itemData(i) for i in range(w.lang.count())], ["ru", "en"])
        for previous, expected in (("uk", "ru"), ("be", "ru"), ("colemak", "en"), ("dvorak", "en")):
            with self.subTest(previous=previous):
                w.store.settings(w.uid, {"layout": previous, "next_id": 8})
                w.load_profile()
                self.assertEqual(w.lang.currentData(), expected)
                self.assertEqual(w.store.settings(w.uid)["layout"], expected)
                self.assertEqual(w.pick.currentIndex(), 0)

    def test_ime_and_progress(self):
        w=self.w
        QTest.mouseClick(w.start_button,Qt.LeftButton)
        target=w.session.target
        for c in target:
            event=QInputMethodEvent()
            event.setCommitString(c)
            self.app.sendEvent(w.area,event)
        self.assertIsNone(w.session)
        self.assertEqual(w.pick.currentIndex(),1)
        self.assertEqual(w.store.history(1)[0]["metrics"]["accuracy"],100)

    def test_exam_paste_repeat(self):
        w=self.w
        w.mode.setCurrentText("Экзамен")
        w.begin()
        self.app.clipboard().setText("abc")
        QTest.keyClick(w.area,Qt.Key_V,Qt.ControlModifier)
        event=QKeyEvent(QKeyEvent.KeyPress,Qt.Key_A,Qt.NoModifier,"a",True,1)
        self.app.sendEvent(w.area,event)
        self.assertEqual(w.session.attempts,0)
        self.assertFalse(w.board.isVisible())

    def test_free_pause(self):
        w=self.w
        w.mode.setCurrentText("Свободная печать")
        w.begin()
        QTest.keyClicks(w.area,"test")
        w.pause()
        QTest.keyClicks(w.area,"hidden")
        w.pause()
        QTest.keyClick(w.area,Qt.Key_Backspace)
        self.assertEqual(w.session.typed,list("tes"))
        w.finish()
        self.assertNotIn("tes",str(w.store.history(1)[0]["metrics"].values()))

    def test_layout_warning_and_focus(self):
        w=self.w
        w.begin()
        QTest.keyClick(w.area,Qt.Key_Q)
        self.assertIn("раскладку",w.tip.text())
        from PyQt5.QtGui import QFocusEvent
        from PyQt5.QtCore import QEvent
        self.app.sendEvent(w.area,QFocusEvent(QEvent.FocusOut))
        self.assertIsNotNone(w.session.pause_at)

    def test_shift_digits_punctuation(self):
        w=self.w
        w.lang.setCurrentIndex(w.lang.findData("en"))
        w.mode.setCurrentText("Свободная печать")
        w.begin()
        for key,char in [(Qt.Key_A,"A"),(Qt.Key_Semicolon,":"),(Qt.Key_7,"7")]:
            event=QKeyEvent(QKeyEvent.KeyPress,key,Qt.KeypadModifier if char=="7" else Qt.ShiftModifier,char)
            self.app.sendEvent(w.area,event)
        self.assertEqual("".join(w.session.typed),"A:7")

    def test_timed_completion(self):
        w=self.w
        w.mode.setCurrentText("Экзамен")
        w.begin()
        w.write(w.session.target[:1])
        w.session.start-=61
        w.tick()
        self.assertIsNone(w.session)
        self.assertTrue(w.store.history(1)[0]["metrics"]["completed"])

    def test_small_window(self):
        self.w.resize(1000,700)
        self.app.processEvents()
        self.assertLessEqual(self.w.width(),1024)
        self.assertLessEqual(self.w.height(),768)
        self.assertTrue(self.w.finish_button.visibleRegion().boundingRect().isValid())

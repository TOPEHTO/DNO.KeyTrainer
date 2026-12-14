import sys
from PyQt5.QtCore import Qt, QTranslator, QLibraryInfo, QLocale
from PyQt5.QtWidgets import QApplication
from .app import Window


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    app=QApplication(sys.argv)
    app.setApplicationName("DNO.KeyTrainer")
    QLocale.setDefault(QLocale(QLocale.Russian))
    translator=QTranslator()
    if translator.load("qtbase_ru",QLibraryInfo.location(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    window=Window()
    window.show()
    return app.exec_()


if __name__=="__main__":
    sys.exit(main())

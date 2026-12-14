import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from keytrainer.imports import import_text,LIMIT


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/"text.txt"

    def test_encodings(self):
        for encoding in ("utf-8","utf-16","cp1251","koi8-r"):
            self.path.write_bytes("Ёж\r\nдом".encode(encoding))
            self.assertEqual(import_text(self.path,encoding),"Ёж\nдом")

    def test_size(self):
        self.path.write_bytes(b"a"*(LIMIT+1))
        with self.assertRaises(ValueError):
            import_text(self.path)

    def test_office(self):
        path=self.path.with_suffix(".docx")
        with ZipFile(path,"w") as z:
            z.writestr("word/document.xml",'<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:t>Ёж</w:t></w:p></w:r>')
        self.assertEqual(import_text(path),"Ёж")
        with ZipFile(path,"w") as z:
            z.writestr("word/document.xml",'<!DOCTYPE x><x/>')
        with self.assertRaises(ValueError):
            import_text(path)

    def test_bad_archive(self):
        path=self.path.with_suffix(".odt")
        path.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            import_text(path)

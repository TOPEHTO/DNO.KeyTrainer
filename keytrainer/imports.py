from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,BadZipFile
from .dialogs import LIMIT,read_file


def import_text(path,encoding="utf-8-sig"):
    suffix=Path(path).suffix.lower()
    if suffix not in (".odt",".docx"):
        return read_file(path,encoding).replace("\r\n","\n").replace("\r","\n")
    if Path(path).stat().st_size>8*LIMIT:
        raise ValueError("Документ превышает допустимый размер")
    word=suffix==".docx"
    entry="word/document.xml" if word else "content.xml"
    ns="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}" if word else "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    try:
        with ZipFile(path) as archive:
            info=archive.getinfo(entry)
            if info.file_size>LIMIT:
                raise ValueError("Слишком большой текстовый раздел")
            with archive.open(info) as stream:
                raw=stream.read(LIMIT+1)
        if len(raw)>LIMIT:
            raise ValueError("Превышен допустимый размер")
        xml=raw.decode("utf-8-sig")
        if "<!DOCTYPE" in xml or "<!ENTITY" in xml:
            raise ValueError("DTD и внешние сущности запрещены")
        root=ET.fromstring(xml)
        return "\n".join("".join(t.text or "" for t in p.iter(ns+"t")) if word else "".join(p.itertext()) for p in root.iter(ns+"p"))
    except (KeyError,BadZipFile,ET.ParseError,RuntimeError,NotImplementedError) as e:
        raise ValueError("Не удалось прочитать текст документа") from e

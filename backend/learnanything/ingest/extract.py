#file type sniffing and text extraction, plain functions that are safe to run in a child process
import zipfile
from pathlib import Path

from . import markdown
from . import office
from . import pdf
from . import web
from .units import Extracted
from .units import Unit
from .units import UnsupportedFile
from .units import allowedExt
from .units import sniff

maxZipBytes = 500 * 1024 * 1024


#refuse office files that expand to a huge size, a zip bomb
def checkZip(path, limit=maxZipBytes):
    try:
        with zipfile.ZipFile(path) as archive:
            total = 0
            for info in archive.infolist():
                total += info.file_size
            if total > limit:
                raise UnsupportedFile("This file expands to more than 500 MB (possible zip bomb).")
    except zipfile.BadZipFile as error:
        raise UnsupportedFile("This file is damaged or not a real Office/EPUB document.") from error


#read a pdf with the reader the settings prefer, the optional readers fall back to pdfium
def extractPdf(path, filename, maxPages, prefer):
    if prefer == "docling":
        try:
            return pdf.readDocling(path, filename)
        except ImportError:
            pass
    if prefer in ("pymupdf", "auto"):
        try:
            import pymupdf
            if prefer == "pymupdf":
                return pdf.readPdfMupdf(path, filename, maxPages)
        except ImportError:
            pass
    return pdf.readPdf(path, filename, maxPages)


#read one file, kind comes from sniff, this runs in a child process
def extract(path, kind, filename, maxPages=2000, prefer="auto"):
    path = Path(path)
    if kind in ("docx", "pptx", "epub"):
        checkZip(path)
    if kind == "pdf":
        return extractPdf(path, filename, maxPages, prefer)
    if kind == "docx":
        if prefer == "docling":
            try:
                return pdf.readDocling(path, filename)
            except ImportError:
                pass
        return office.readDocx(path, filename)
    if kind == "pptx":
        return office.readPptx(path, filename)
    if kind == "epub":
        return web.readEpub(path, filename)
    stem = Path(filename).stem
    if kind == "image":
        unit = Unit("", heading=stem, page=1, needsVision=True, image=office.toPng(path.read_bytes()))
        return Extracted("image", stem, 1, [unit])
    raw = path.read_bytes().decode("utf-8", errors="replace")
    if kind == "html":
        return web.readHtml(raw, filename)
    if kind == "markdown":
        title = markdown.markdownTitle(raw) or stem
        return Extracted("markdown", title, 0, markdown.markdownUnits(raw))
    if kind == "notebook":
        return markdown.readNotebook(raw, filename)
    return Extracted("text", stem, 0, markdown.plainUnits(raw, stem))

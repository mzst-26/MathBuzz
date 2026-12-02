#text and scan extraction from pdf files with pypdfium2, pymupdf and docling are optional
import io
import re
from pathlib import Path

from .markdown import markdownUnits
from .units import Extracted
from .units import Unit
from .units import UnsupportedFile
from .units import maxVisionPages

garblePattern = re.compile(r"\(cid:\d+\)|�")
#the longest side of a rendered scan in pixels, page sizes come from the file so they are capped
maxScanSide = 2000.0


#the toc entries as (level, title, page index) sorted by page
def readToc(doc):
    toc = []
    try:
        for item in doc.get_toc(max_depth=3):
            index = item.page_index
            if index is not None and item.title:
                toc.append((item.level, item.title.strip(), int(index)))
    except Exception:
        toc = []
    toc.sort(key=tocKey)
    return toc


#the sort key of a toc entry
def tocKey(entry):
    return (entry[2], entry[0])


#the heading path of a page from the toc
def headingFor(toc, pageIndex):
    path = {}
    for level, title, index in toc:
        if index > pageIndex:
            break
        path[level] = title
        for deeper in list(path):
            if deeper > level:
                del path[deeper]
    names = []
    for level in sorted(path):
        names.append(path[level])
    return " > ".join(names)


#how much of the page area is covered by images, 0 when it cannot be told
def imageCoverage(page, pdfiumRaw, area):
    try:
        covered = 0.0
        for obj in page.get_objects(filter=[pdfiumRaw.FPDF_PAGEOBJ_IMAGE], max_depth=2):
            if hasattr(obj, "get_bounds"):
                bounds = obj.get_bounds()
            else:
                bounds = obj.get_pos()
            left, bottom, right, top = bounds
            covered += max(0.0, right - left) * max(0.0, top - bottom)
        if not area:
            return 0.0
        return min(1.0, covered / area)
    except Exception:
        return 0.0


#the text layer of a page with line ends tidied
def pageText(page):
    textPage = page.get_textpage()
    text = textPage.get_text_range() or ""
    textPage.close()
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    return re.sub(r"[ \t]+\n", "\n", text).strip()


#a png of a page for the vision model
def renderPage(page, width, height):
    scale = max(0.05, min(1.6, maxScanSide / max(width, height, 1.0)))
    image = page.render(scale=scale).to_pil()
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


#slide decks exported as pdf get one unit per page and the first line as the title
def markSlides(units):
    for unit in units:
        unit.slide = True
        first = ""
        for line in unit.text.split("\n"):
            if line.strip():
                first = line.strip()
                break
        if first and len(first) < 90:
            if unit.heading:
                unit.heading = unit.heading + " > " + first
            else:
                unit.heading = first


#read a pdf with pypdfium2 (Apache and BSD)
def readPdf(path, filename, maxPages):
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfiumRaw

    doc = pdfium.PdfDocument(str(path))
    count = len(doc)
    if count > maxPages:
        raise UnsupportedFile(f"This PDF has {count} pages; the limit is {maxPages}.")
    metaTitle = ""
    if hasattr(doc, "get_metadata_value"):
        metaTitle = (doc.get_metadata_value("Title") or "").strip()
    toc = readToc(doc)
    units = []
    warnings = []
    visionUsed = 0
    landscape = 0
    for i in range(count):
        page = doc[i]
        width, height = page.get_size()
        if width > height:
            landscape += 1
        text = pageText(page)
        area = width * height
        garbled = len(garblePattern.findall(text)) > max(3, 0.02 * len(text))
        sparse = len(text) < 200 and imageCoverage(page, pdfiumRaw, area) > 0.5
        empty = len(text.strip()) < 15
        needsVision = garbled or sparse
        if not needsVision and empty and imageCoverage(page, pdfiumRaw, area) > 0.05:
            needsVision = True
        heading = headingFor(toc, i)
        if needsVision and visionUsed < maxVisionPages:
            visionUsed += 1
            keep = text
            if garbled:
                keep = ""
            units.append(Unit(keep, heading=heading, page=i + 1, needsVision=True,
                              image=renderPage(page, width, height), extractor="vision"))
        elif text:
            units.append(Unit(text, heading=heading, page=i + 1, extractor="pdfium"))
        page.close()
    if visionUsed >= maxVisionPages:
        warnings.append(f"Only the first {maxVisionPages} scanned pages were sent to the vision model.")
    doc.close()
    if count > 0 and landscape / count > 0.8:
        markSlides(units)
    title = Path(filename).stem
    if metaTitle and len(metaTitle) > 3:
        title = metaTitle
    return Extracted("pdf", title, count, units, warnings)


#read a pdf with pymupdf, optional because of its AGPL licence
def readPdfMupdf(path, filename, maxPages):
    import pymupdf

    doc = pymupdf.open(str(path))
    if doc.page_count > maxPages:
        raise UnsupportedFile(f"This PDF has {doc.page_count} pages; the limit is {maxPages}.")
    units = []
    i = 0
    for page in doc:
        text = page.get_text("text").strip()
        if len(text) < 15:
            pixels = page.get_pixmap(dpi=120)
            units.append(Unit("", page=i + 1, needsVision=True, image=pixels.tobytes("png"), extractor="vision"))
        else:
            units.append(Unit(text, page=i + 1, extractor="pymupdf"))
        i += 1
    title = doc.metadata.get("title") or Path(filename).stem
    return Extracted("pdf", title, doc.page_count, units)


#read a file with docling, the optional high fidelity tier
def readDocling(path, filename):
    from docling.document_converter import DocumentConverter

    result = DocumentConverter().convert(str(path))
    text = result.document.export_to_markdown()
    return Extracted("docling", Path(filename).stem, 0, markdownUnits(text))

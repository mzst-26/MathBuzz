#text extraction from word and powerpoint files
import io
import re
from pathlib import Path

from .markdown import dropDeeper
from .markdown import headingPath
from .units import Extracted
from .units import Unit

maxPictureSide = 1600
maxPicturePixels = 60000000


#a png of image bytes, the picture is shrunk and checked against decompression bombs
def toPng(data, maxSide=maxPictureSide):
    from PIL import Image
    from PIL import ImageOps

    #rule 0: Pillow reads this module attribute
    Image.MAX_IMAGE_PIXELS = maxPicturePixels
    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image)
    image.thumbnail((maxSide, maxSide))
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


#a table as markdown rows
def docxTable(table):
    rows = []
    for row in table.rows:
        cells = []
        for cell in row.cells:
            cells.append(cell.text.strip().replace("\n", " "))
        rows.append("| " + " | ".join(cells) + " |")
    if rows:
        rows.insert(1, "|" + "---|" * (rows[0].count("|") - 1))
    return "\n".join(rows)


#read a docx, headings make the heading path and tables become markdown
def readDocx(path, filename):
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = docx.Document(str(path))
    units = []
    stack = {}
    buffer = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = Paragraph(child, document)
            text = paragraph.text.strip()
            if not text:
                continue
            style = ""
            if paragraph.style is not None:
                style = paragraph.style.name or ""
            match = re.match(r"Heading (\d)", style)
            if match or style == "Title":
                if buffer:
                    units.append(Unit("\n".join(buffer), heading=headingPath(stack), extractor="docx"))
                    buffer.clear()
                level = 0
                if match:
                    level = int(match.group(1))
                stack[level] = text
                dropDeeper(stack, level)
            else:
                bullet = ""
                if "List" in style:
                    bullet = "- "
                buffer.append(bullet + text)
        elif tag == "tbl":
            table = docxTable(Table(child, document))
            if table:
                buffer.append(table)
    if buffer:
        units.append(Unit("\n".join(buffer), heading=headingPath(stack), extractor="docx"))
    title = (document.core_properties.title or "").strip() or Path(filename).stem
    return Extracted("docx", title, 0, units)


#the text parts of a slide and its biggest picture as (parts, title, picture)
def slideParts(slide):
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    title = ""
    parts = []
    biggest = None
    for shape in slide.shapes:
        isTitle = False
        if shape.is_placeholder and shape.placeholder_format.type is not None and shape.has_text_frame:
            isTitle = "TITLE" in str(shape.placeholder_format.type)
        if isTitle:
            title = shape.text_frame.text.strip()
            continue
        if shape.has_text_frame:
            text = shape.text_frame.text.strip()
            if text:
                parts.append(text)
        if getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                cells = []
                for cell in row.cells:
                    cells.append(cell.text.strip())
                parts.append("| " + " | ".join(cells) + " |")
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            try:
                area = int(shape.width) * int(shape.height)
                if biggest is None or area > biggest[0]:
                    biggest = (area, shape.image.blob)
            except Exception:
                pass
    return parts, title, biggest


#read a pptx, one unit per slide, a slide that is only a picture goes to the vision model
def readPptx(path, filename):
    from pptx import Presentation

    presentation = Presentation(str(path))
    units = []
    number = 0
    for slide in presentation.slides:
        number += 1
        parts, title, biggest = slideParts(slide)
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        body = "\n".join(parts)
        if notes:
            body += f"\n\nSpeaker notes: {notes}"
        heading = title or f"Slide {number}"
        if len(body.strip()) < 25 and biggest is not None:
            units.append(Unit(body, heading=heading, page=number, slide=True, needsVision=True,
                              image=toPng(biggest[1]), extractor="vision"))
        elif body.strip() or title:
            prefix = ""
            if title:
                prefix = title + "\n"
            units.append(Unit(prefix + body, heading=heading, page=number, slide=True, extractor="pptx"))
    return Extracted("pptx", Path(filename).stem, len(presentation.slides), units)

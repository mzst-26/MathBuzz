#the pieces every extractor returns, the file kinds that are allowed and the check of the file head
from pathlib import Path

allowedExt = {
    ".pdf": "pdf", ".docx": "docx", ".pptx": "pptx", ".epub": "epub",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image", ".gif": "image",
    ".html": "html", ".htm": "html", ".md": "markdown", ".markdown": "markdown",
    ".txt": "text", ".tex": "text", ".csv": "text", ".rst": "text", ".json": "text",
    ".py": "text", ".m": "text", ".ipynb": "notebook", ".srt": "text", ".vtt": "text",
}
maxVisionPages = 80


#raised when a file cannot be used, the text is shown to the student
class UnsupportedFile(ValueError):
    pass


#a piece of a source with its heading path and its page or slide anchor, scans carry a png for the vision model
class Unit:

    def __init__(self, text, heading="", page=None, pageEnd=None, slide=False, needsVision=False, image=None,
                 extractor="text"):
        self.text = text
        self.heading = heading
        self.page = page
        self.pageEnd = pageEnd
        self.slide = slide
        self.needsVision = needsVision
        self.image = image
        self.extractor = extractor


#everything read from one file
class Extracted:

    def __init__(self, kind, title, pages, units, warnings=None):
        self.kind = kind
        self.title = title
        self.pages = pages
        self.units = units
        self.warnings = warnings or []


#true when the head of an image file looks like a png, jpeg, gif or webp
def isImageHead(head):
    if head.startswith(b"\x89PNG") or head.startswith(b"\xff\xd8\xff") or head[:4] == b"GIF8":
        return True
    return head[:4] == b"RIFF" and head[8:12] == b"WEBP"


#the document kind, the extension and the magic bytes of the file must agree
def sniff(filename, head):
    ext = Path(filename).suffix.lower()
    kind = allowedExt.get(ext)
    if kind is None:
        raise UnsupportedFile(f"'{ext or filename}' files aren't supported yet.")
    zipHead = head.startswith(b"PK\x03\x04")
    checks = {
        "pdf": head.startswith(b"%PDF"),
        "docx": zipHead,
        "pptx": zipHead,
        "epub": zipHead,
        "image": isImageHead(head),
    }
    ok = checks.get(kind)
    #text like kinds have no magic bytes, binaries are rejected
    if ok is None:
        if b"\x00" in head[:4096]:
            raise UnsupportedFile("This file looks binary, not text.")
        ok = True
    if not ok:
        raise UnsupportedFile(f"The file's contents don't match its '{ext}' extension.")
    return kind

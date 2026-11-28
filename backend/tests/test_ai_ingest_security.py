#ingestion, chunking, citations and upload security
import io
import unittest

from testing import AppTestCase
from testing import makePdf
from testing import tempFolder
from testing import waitJobs

from learnanything.ingest.chunking import chunkMax
from learnanything.ingest.chunking import chunkUnits
from learnanything.ingest.chunking import countTokens
from learnanything.ingest.extract import extract
from learnanything.ingest.isolate import guardVisionText
from learnanything.ingest.units import Unit
from learnanything.ingest.units import UnsupportedFile
from learnanything.ingest.units import sniff
from learnanything.ingest.web import readHtml
from learnanything.tutor.sources import cleanCitations
from learnanything.tutor.sources import citedNumbers


class TestCitations(unittest.TestCase):

    def testCitationsToMissingSourcesAreRemoved(self):
        self.assertEqual(cleanCitations("Yes [1] and [7], also [2, 9].", 2), "Yes [1] and, also [2].")

    def testCitedNumbersAreSorted(self):
        self.assertEqual(citedNumbers("a [3] b [1, 2] c [3]"), [1, 2, 3])


class TestIngestion(unittest.TestCase):

    def testSniffChecksMagicBytes(self):
        self.assertEqual(sniff("a.pdf", b"%PDF-1.7"), "pdf")
        for name, head in (("evil.pdf", b"MZ\x90\x00 windows exe"), ("x.exe", b"MZ"),
                           ("notes.txt", b"\x00\x01\x02binary")):
            with self.subTest(name=name):
                with self.assertRaises(UnsupportedFile):
                    sniff(name, head)

    def testPdfExtractionKeepsPages(self):
        folder = tempFolder(self)
        path = folder / "x.pdf"
        path.write_bytes(makePdf(["Page one about entropy and information.", "Page two about cross-entropy loss."]))
        found = extract(str(path), "pdf", "x.pdf")
        self.assertEqual(found.pages, 2)
        pages = []
        for unit in found.units:
            pages.append(unit.page)
        self.assertEqual(pages, [1, 2])
        self.assertIn("entropy", found.units[0].text)

    def testDocxExtractionKeepsHeadingsAndTables(self):
        import docx
        folder = tempFolder(self)
        document = docx.Document()
        document.add_heading("Chapter 1: Vectors", level=1)
        document.add_paragraph("A vector has magnitude and direction.")
        document.add_heading("Dot product", level=2)
        document.add_paragraph("The dot product measures alignment.")
        table = document.add_table(rows=2, cols=2)
        values = ["a", "b", "1", "2"]
        for i in range(4):
            table.cell(i // 2, i % 2).text = values[i]
        document.save(folder / "v.docx")
        found = extract(str(folder / "v.docx"), "docx", "v.docx")
        headings = []
        tables = False
        for unit in found.units:
            headings.append(unit.heading)
            if "| a | b |" in unit.text:
                tables = True
        self.assertIn("Chapter 1: Vectors", headings)
        self.assertIn("Chapter 1: Vectors > Dot product", headings)
        self.assertTrue(tables)

    def testPptxExtractionSendsPictureSlidesToVision(self):
        from PIL import Image
        from pptx import Presentation
        from pptx.util import Inches
        folder = tempFolder(self)
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[1])
        slide.shapes.title.text = "Gradient descent"
        slide.placeholders[1].text = "Step against the gradient"
        slide.notes_slide.notes_text_frame.text = "Mention the learning rate"
        picture = presentation.slides.add_slide(presentation.slide_layouts[6])
        image = io.BytesIO()
        Image.new("RGB", (300, 200), "blue").save(image, format="PNG")
        image.seek(0)
        picture.shapes.add_picture(image, Inches(1), Inches(1))
        presentation.save(folder / "g.pptx")
        found = extract(str(folder / "g.pptx"), "pptx", "g.pptx")
        self.assertEqual(found.units[0].heading, "Gradient descent")
        self.assertIn("learning rate", found.units[0].text)
        self.assertTrue(found.units[1].needsVision)
        self.assertTrue(found.units[1].image)

    def testHtmlExtractionDropsScripts(self):
        html = ("<html><head><title>T</title><script>alert(1)</script></head><body><h1>Intro</h1>"
                "<p>Hello world</p><h2>Part</h2><p>More <b>text</b></p></body></html>")
        found = readHtml(html, "t.html")
        texts = []
        for unit in found.units:
            texts.append(unit.text)
        text = " ".join(texts)
        self.assertNotIn("alert", text)
        self.assertIn("Hello world", text)
        self.assertEqual(found.units[-1].heading, "Intro > Part")
        self.assertEqual(found.title, "T")

    def testMarkdownAndNotebookAndTextExtraction(self):
        folder = tempFolder(self)
        (folder / "a.md").write_text("# Title\nintro\n## Part\nbody\n```\n# not a heading\n```\n")
        found = extract(str(folder / "a.md"), "markdown", "a.md")
        self.assertEqual(found.title, "Title")
        self.assertEqual(found.units[-1].heading, "Title > Part")
        self.assertIn("# not a heading", found.units[-1].text)
        (folder / "n.ipynb").write_text('{"cells": [{"cell_type": "code", "source": ["x = 1"]}]}')
        notebook = extract(str(folder / "n.ipynb"), "notebook", "n.ipynb")
        self.assertIn("x = 1", notebook.units[0].text)
        (folder / "t.txt").write_text("plain words")
        plain = extract(str(folder / "t.txt"), "text", "t.txt")
        self.assertEqual(plain.units[0].heading, "t")

    def testChunkingRespectsCapsAndSections(self):
        parts = []
        for i in range(20):
            parts.append(f"Paragraph {i} " + "word " * 120)
        units = [Unit("\n\n".join(parts), heading="A", page=1), Unit("short tail", heading="B", page=9),
                 Unit("Slide text", heading="S1", page=3, slide=True)]
        chunks = chunkUnits(units)
        headings = set()
        for chunk in chunks:
            self.assertLessEqual(chunk.tokens, chunkMax)
            headings.add(chunk.heading)
        self.assertEqual(headings, {"A", "B", "S1"})
        self.assertGreaterEqual(countTokens("hello world"), 1)

    def testChunkingKeepsCodeFencesWhole(self):
        lines = []
        for i in range(30):
            lines.append(f"line {i}")
        code = "```\n" + "\n".join(lines) + "\n```"
        chunks = chunkUnits([Unit("before\n\n" + code + "\n\nafter", heading="C", page=1)])
        found = False
        for chunk in chunks:
            if "line 0" in chunk.text and "line 29" in chunk.text:
                found = True
        self.assertTrue(found)

    def testPageRangeOfAChunk(self):
        units = [Unit("one " * 50, heading="A", page=2), Unit("two " * 50, heading="A", page=3)]
        chunks = chunkUnits(units)
        self.assertEqual((chunks[0].page, chunks[0].pageEnd), (2, 3))

    def testVisionLoopGuard(self):
        looped = "Intro\n" + "the same line again\n" * 50
        self.assertLessEqual(guardVisionText(looped).count("the same line again"), 3)


class TestUploads(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testUploadsAreValidated(self):
        space = self.client.post("/api/spaces", json={"title": "x"}).json()
        files = [("files", ("fake.pdf", b"MZ not a pdf", "application/pdf")),
                 ("files", ("empty.txt", b"", "text/plain")),
                 ("files", ("run.sh", b"#!/bin/sh", "text/x-sh"))]
        results = self.client.post(f"/api/spaces/{space['id']}/documents", files=files).json()
        oks = []
        for item in results:
            oks.append(item["ok"])
        self.assertEqual(oks, [False, False, False])

    def testUploadWithoutFilesIsRejected(self):
        space = self.client.post("/api/spaces", json={"title": "x"}).json()
        self.assertEqual(self.client.post(f"/api/spaces/{space['id']}/documents").status_code, 422)

    def testUploadedHtmlIsNeverServedAsAPage(self):
        space = self.client.post("/api/spaces", json={"title": "x"}).json()
        page = b"<h1>Hi</h1><p>Some text about cells and biology.</p><script>steal()</script>"
        results = self.client.post(f"/api/spaces/{space['id']}/documents",
                                   files=[("files", ("p.html", page, "text/html"))]).json()
        waitJobs(self.client, space["id"])
        response = self.client.get(f"/api/documents/{results[0]['id']}/file")
        self.assertEqual(response.headers["content-type"], "application/octet-stream")
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertIn("sandbox", response.headers["content-security-policy"])

    def testPdfIsShownByTheBrowserViewer(self):
        space = self.client.post("/api/spaces", json={"title": "x"}).json()
        files = [("files", ("a.pdf", makePdf(["Some text about cells."]), "application/pdf"))]
        results = self.client.post(f"/api/spaces/{space['id']}/documents", files=files).json()
        response = self.client.get(f"/api/documents/{results[0]['id']}/file")
        self.assertEqual(response.headers["content-type"], "application/pdf")
        self.assertEqual(response.headers["content-disposition"], "inline")
        self.assertIn("object-src", response.headers["content-security-policy"])
        self.assertEqual(response.headers["cross-origin-resource-policy"], "same-origin")

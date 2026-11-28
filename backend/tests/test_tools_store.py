#tests for the tool cache keys, the memo cache and the artefact store
import json
import unittest

from testing import tempFolder

from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.artifacts import mimeFor
from learnanything.tools.cache import MemoCache
from learnanything.tools.cache import cacheKey
from learnanything.tools.cache import canonicalJson


class TestCacheKey(unittest.TestCase):

    def testKeyOrderDoesNotMatter(self):
        first = cacheKey("graphviz", "draw", "conceptMap", {"a": 1, "b": [1, 2]}, "2.43")
        second = cacheKey("graphviz", "draw", "conceptMap", {"b": [1, 2], "a": 1}, "2.43")
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)

    def testEveryPartChangesTheKey(self):
        base = cacheKey("t", "a", "tp", {"x": 1}, "1.0", templateVersion=1, quality="preview")
        others = [
            cacheKey("u", "a", "tp", {"x": 1}, "1.0", templateVersion=1, quality="preview"),
            cacheKey("t", "b", "tp", {"x": 1}, "1.0", templateVersion=1, quality="preview"),
            cacheKey("t", "a", "tq", {"x": 1}, "1.0", templateVersion=1, quality="preview"),
            cacheKey("t", "a", "tp", {"x": 2}, "1.0", templateVersion=1, quality="preview"),
            cacheKey("t", "a", "tp", {"x": 1}, "1.1", templateVersion=1, quality="preview"),
            cacheKey("t", "a", "tp", {"x": 1}, "1.0", templateVersion=2, quality="preview"),
            cacheKey("t", "a", "tp", {"x": 1}, "1.0", templateVersion=1, quality="final"),
        ]
        for other in others:
            with self.subTest(other=other):
                self.assertNotEqual(base, other)

    def testCanonicalJsonIsStable(self):
        self.assertEqual(canonicalJson({"b": 1, "a": "é"}), '{"a":"é","b":1}')


class TestMemoCache(unittest.TestCase):

    def testOldestEntryGoesFirst(self):
        memo = MemoCache(limit=2)
        memo.put("a", 1)
        memo.put("b", 2)
        #reading a makes it the newest
        self.assertEqual(memo.get("a"), 1)
        memo.put("c", 3)
        self.assertIsNone(memo.get("b"))
        self.assertEqual(memo.get("a"), 1)
        self.assertEqual(memo.get("c"), 3)

    def testKeyForHashesParts(self):
        memo = MemoCache()
        self.assertEqual(memo.keyFor("x", {"a": 1}), memo.keyFor("x", {"a": 1}))
        self.assertNotEqual(memo.keyFor("x", {"a": 1}), memo.keyFor("x", {"a": 2}))


class TestArtifactStore(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)
        self.store = ArtifactStore(self.folder / "artifacts")
        self.work = self.folder / "work"
        self.work.mkdir()
        self.key = "a" * 64

    def writeFile(self, name, data):
        path = self.work / name
        path.write_bytes(data)
        return path

    def testSaveAndReadBack(self):
        png = self.writeFile("out.png", b"\x89PNG fake")
        svg = self.writeFile("out.svg", b"<svg></svg>")
        meta = {"tool": "graphviz", "action": "draw", "template": "conceptMap", "params": {"a": 1}}
        manifest = self.store.save(self.key, [png, svg], meta, result={"n": 2})
        self.assertEqual(manifest["hash"], self.key)
        names = []
        for item in manifest["files"]:
            names.append(item["name"])
        self.assertEqual(names, ["out.png", "out.svg"])
        self.assertEqual(manifest["files"][0]["mime"], "image/png")
        again = self.store.manifest(self.key)
        self.assertEqual(again["result"], {"n": 2})
        self.assertEqual(again["tool"], "graphviz")
        path = self.store.filePath(self.key, "out.svg")
        self.assertEqual(path.read_bytes(), b"<svg></svg>")

    def testOnlyManifestFilesAreServed(self):
        png = self.writeFile("out.png", b"x")
        self.store.save(self.key, [png], {"tool": "t"})
        folder = self.store.folder(self.key)
        (folder / "extra.png").write_bytes(b"y")
        self.assertIsNone(self.store.filePath(self.key, "extra.png"))
        self.assertIsNone(self.store.filePath(self.key, "manifest.json"))
        self.assertIsNone(self.store.filePath(self.key, "../out.png"))
        self.assertIsNone(self.store.filePath(self.key, "..%2fout.png"))
        self.assertIsNone(self.store.filePath("../" + self.key, "out.png"))
        self.assertIsNone(self.store.filePath("ABC", "out.png"))
        self.assertIsNone(self.store.manifest("not-a-hash"))

    def testUnknownKindsAndBigFilesAreLeftOut(self):
        script = self.writeFile("evil.js", b"alert(1)")
        big = self.writeFile("big.png", b"x" * 2000)
        small = self.writeFile("ok.png", b"x")
        store = ArtifactStore(self.folder / "capped", maxBytes=1000)
        manifest = store.save(self.key, [script, big, small], {"tool": "t"})
        names = []
        for item in manifest["files"]:
            names.append(item["name"])
        self.assertEqual(names, ["ok.png"])
        self.assertEqual(len(manifest["skipped"]), 2)

    def testSaveTwiceKeepsTheFirst(self):
        first = self.writeFile("a.png", b"1")
        self.store.save(self.key, [first], {"tool": "t"})
        second = self.writeFile("b.png", b"2")
        manifest = self.store.save(self.key, [second], {"tool": "t"})
        self.assertEqual(manifest["files"][0]["name"], "a.png")

    def testManifestFileIsJson(self):
        png = self.writeFile("out.png", b"x")
        self.store.save(self.key, [png], {"tool": "t"})
        text = (self.store.folder(self.key) / "manifest.json").read_text("utf-8")
        self.assertEqual(json.loads(text)["hash"], self.key)

    def testMimeTypes(self):
        self.assertEqual(mimeFor("a.glb"), "model/gltf-binary")
        self.assertEqual(mimeFor("a.mp4"), "video/mp4")
        self.assertEqual(mimeFor("a.svg"), "image/svg+xml")
        self.assertIsNone(mimeFor("a.exe"))


if __name__ == "__main__":
    unittest.main()

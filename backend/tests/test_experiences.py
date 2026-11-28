#tests for the interactive experience registry and the experience block
import unittest

from learnanything.experiences.registry import cleanExperience
from learnanything.experiences.registry import pickExperience
from learnanything.ai.page_schema import blockSchema
from learnanything.core.schema import validate


class ExperienceTests(unittest.TestCase):

    #a music subject gets the music widgets first
    def testPickMusic(self):
        picked = pickExperience("Piano for beginners")
        self.assertEqual(picked[0], "instrument")

    #an unknown subject still gets the general widgets
    def testPickAny(self):
        picked = pickExperience("Knitting", budget=5)
        self.assertIn("predict-reveal", picked)
        self.assertNotIn("instrument", picked)

    #an expression with an unknown name is refused
    def testUnsafeExpression(self):
        spec = {"expr": "__import__(x)", "params": []}
        self.assertIsNone(cleanExperience({"kind": "function-explorer", "spec": spec}))

    #a good graph is kept with its sliders held in range
    def testFunction(self):
        spec = {"expr": "a*x^2", "params": [{"name": "a", "min": -3, "max": 3, "value": 9}]}
        e = cleanExperience({"kind": "function-explorer", "spec": spec, "ask": "What does a do?"})
        self.assertEqual(e["spec"]["params"][0]["value"], 3)
        self.assertEqual(e["ask"], "What does a do?")

    #a picture from an unknown host is dropped
    def testImageHost(self):
        spec = {"src": "https://evil.example/x.png", "credit": "x",
                "labels": [{"x": 1, "y": 1, "text": "a"}, {"x": 2, "y": 2, "text": "b"}]}
        self.assertIsNone(cleanExperience({"kind": "labelled-image", "spec": spec}))

    #an unknown kind is dropped and logged
    def testUnknownKind(self):
        log = []
        self.assertIsNone(cleanExperience({"kind": "rocket", "spec": {}}, log))
        self.assertEqual(len(log), 1)

    #ear trainer falls back to a starter set
    def testEarFallback(self):
        e = cleanExperience({"kind": "ear-trainer", "spec": {"items": ["nonsense"]}})
        self.assertEqual(len(e["spec"]["items"]), 3)

    #the page schema accepts an experience block
    def testSchema(self):
        e = cleanExperience({"kind": "order", "spec": {"items": ["a", "b", "c"]}})
        block = {"type": "experience", "experience": e}
        clean, errors = validate(blockSchema, block)
        self.assertEqual(errors, [])
        self.assertEqual(clean["experience"]["kind"], "order")


if __name__ == "__main__":
    unittest.main()


class MoreExperienceTests(unittest.TestCase):

    def clean(self, kind, spec):
        return cleanExperience({"kind": kind, "spec": spec, "ask": "Try it"})

    #the sound and instrument widgets keep good settings and hold numbers in range
    def testMusicKinds(self):
        fret = self.clean("fretboard", {"instrument": "guitar", "frets": 99, "highlight": ["C", "E"], "shape": "C"})
        self.assertLessEqual(fret["spec"]["frets"], 24)
        self.assertIsNotNone(self.clean("note-map", {"notes": ["C4", "E4"], "show": ["staff", "piano"]}))
        drums = self.clean("rhythm-grid", {"steps": 16, "bpm": 900, "tracks": [{"name": "kick", "pattern": "x..."}]})
        self.assertLessEqual(drums["spec"]["bpm"], 240)
        lab = self.clean("sound-lab", {"freq": 220, "harmonics": [1, 0.5, 0, 0, 0, 0]})
        self.assertEqual(lab["spec"]["freq"], 220)

    #the illustrated organs only name drawings that exist
    def testAnatomy(self):
        self.assertIsNotNone(self.clean("anatomy", {"art": "heart", "mode": "explore"}))
        self.assertIsNone(self.clean("anatomy", {"art": "../../etc/passwd", "mode": "explore"}))

    #the maths, algorithm and art widgets refuse nonsense and keep good settings
    def testOtherKinds(self):
        self.assertIsNotNone(self.clean("shape-lab", {"sides": 4, "show": ["sides", "area"]}))
        self.assertIsNotNone(self.clean("projectile", {"gravity": 9.8, "targetX": 30, "targetR": 2, "maxSpeed": 30}))
        self.assertIsNotNone(self.clean("dice-lab", {"mode": "dice", "count": 2}))
        self.assertIsNotNone(self.clean("bit-flipper", {"bits": 8, "target": 13}))
        self.assertIsNotNone(self.clean("sort-visualiser", {"algorithms": ["bubble"], "size": 12}))
        self.assertIsNotNone(self.clean("colour-lab", {"hue": 210, "sat": 70, "light": 50, "scheme": "triad"}))
        self.assertIsNotNone(self.clean("paint-canvas", {"palette": ["#c0392b"], "brush": "ink", "guide": "grid"}))
        scene = self.clean("sketch-scene", {"style": "ink", "items": [{"shape": "circle", "x": 50, "y": 40,
                                                                      "w": 20, "h": 20, "colour": "#c0392b"},
                                                                      {"shape": "rect", "x": 20, "y": 70, "w": 60,
                                                                       "h": 10, "colour": "#3b78d8"}]})
        self.assertIsNotNone(scene)

    #a path search is cleaned to a small grid with the walls inside it
    def testPathfinder(self):
        spec = {"rows": 500, "cols": 500, "walls": [[1, 1]], "start": [0, 0], "goal": [3, 3], "algorithms": ["bfs"]}
        e = self.clean("pathfinder", spec)
        self.assertLessEqual(e["spec"]["rows"], 20)


class ConsistencyTests(unittest.TestCase):

    def clean(self, kind, spec, ask, context=""):
        return cleanExperience({"kind": kind, "spec": spec, "ask": ask}, None, context)["spec"]

    #the keys that light up are the chords the ask names, in order
    def testChordsFollowTheAsk(self):
        spec = self.clean("instrument", {"octaves": 2, "start": "C4", "highlight": ["C4", "E4", "G4"]},
                          "Play the chords C, G, Am, F.")
        labels = []
        for item in spec["sequence"]:
            labels.append(item["label"])
        self.assertEqual(labels, ["C", "G", "Am", "F"])
        self.assertEqual(spec["sequence"][2]["notes"], ["A4", "C5", "E5"])
        self.assertEqual(spec["highlight"], [])

    #chords named only in the step text above the widget still count
    def testChordsFromTheStep(self):
        spec = self.clean("instrument", {"octaves": 1, "start": "C4", "highlight": ["C4"]}, "Play the progression",
                          "Strum the chords Am, F, C and G.")
        self.assertEqual(spec["sequence"][0]["label"], "Am")

    #the keyboard always reaches every note, even a high one
    def testKeyboardReach(self):
        spec = self.clean("instrument", {"octaves": 1, "start": "C4", "highlight": ["C4", "E6"]}, "")
        self.assertGreaterEqual(spec["octaves"], 2)

    #other kinds follow their ask too
    def testOtherKinds(self):
        self.assertEqual(self.clean("bit-flipper", {"bits": 8, "target": 13}, "Make the number 21.")["target"], 21)
        lungs = self.clean("anatomy", {"art": "heart", "mode": "explore"}, "Tap each part of the lungs.")
        self.assertEqual(lungs["art"], "lungs")
        self.assertEqual(self.clean("dice-lab", {"mode": "dice", "count": 2}, "Flip a coin 100 times.")["mode"],
                         "coin")
        self.assertEqual(self.clean("shape-lab", {"sides": 3, "show": ["sides"]}, "Make a square.")["sides"], 4)
        self.assertEqual(self.clean("pathfinder", {"rows": 9, "cols": 14, "start": [4, 1], "goal": [4, 12],
                                                  "algorithms": ["bfs"]}, "Compare A* with depth first.")["algorithms"],
                         ["dfs", "astar"])
        self.assertEqual(self.clean("metronome", {"bpm": 90, "beats": 4}, "Clap along at 120 bpm in 3/4.")["bpm"], 120)

    #a note-map shows the notes the ask lists
    def testNotes(self):
        spec = self.clean("note-map", {"notes": ["C4"], "show": ["staff"]}, "Play the notes D4 F#4 A4.")
        self.assertEqual(spec["notes"], ["D4", "F#4", "A4"])

    #play-back needs a passage to listen for, show-work needs a brief or criteria
    def testWorkKinds(self):
        self.assertIsNone(cleanExperience({"kind": "play-back", "spec": {"expected": []}, "ask": "Play it"}))
        good = self.clean("play-back", {"expected": []}, "Play the chords C, G, Am, F.")
        self.assertEqual(len(good["expected"]), 4)
        self.assertIsNone(cleanExperience({"kind": "show-work", "spec": {}, "ask": "Draw"}))
        work = self.clean("show-work", {"brief": "Draw a cube", "criteria": []}, "Draw")
        self.assertGreaterEqual(len(work["criteria"]), 2)

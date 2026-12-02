#the maths tool set, what it leaves out and the commands it builds, no network and nothing is installed
import unittest
from pathlib import Path

from learnanything.install.catalogue import toolComponents
from learnanything.install.osinfo import Env
from learnanything.install.recipes import planFor
from learnanything.install.__main__ import readArgs
from learnanything.tools.mathset import droppedTools
from learnanything.tools.mathset import installSet
from learnanything.tools.mathset import isMathsTool
from learnanything.tools.mathset import mathsTools
from learnanything.tools.mathset import onDemandTools
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.detect import Detector


def env(osName, managers, memoryGb=16, root=False):
    return Env(osName, managers, memoryGb, Path("/tmp/x"), isRoot=root, pythonExe="/py/python")


class MathsSetTest(unittest.TestCase):

    def test_sets_do_not_overlap(self):
        self.assertFalse(set(mathsTools) & set(droppedTools))
        for toolId in ("lilypond", "rdkit", "mol3d", "leaflet", "abcjs", "obsidian", "libreoffice"):
            self.assertFalse(isMathsTool(toolId))

    def test_every_tool_is_sorted_into_a_set(self):
        registry = ToolRegistry()
        registry.load()
        for toolId in registry.tools:
            self.assertTrue(isMathsTool(toolId) or toolId in droppedTools, toolId)

    def test_catalogue_and_tools_page_hide_dropped_tools(self):
        ids = [item["id"] for item in toolComponents(mathsOnly=True)]
        for toolId in droppedTools:
            self.assertNotIn("tool:" + toolId, ids)
        self.assertIn("tool:sympy", ids)
        registry = ToolRegistry(detector=Detector(searchPath=""), mathsOnly=True)
        registry.load()
        shown = [item["id"] for item in registry.toolInfo()]
        self.assertEqual(sorted(shown), sorted(mathsTools))

    def test_small_computer_skips_heavy_tools(self):
        self.assertNotIn("manim", installSet(4))
        self.assertIn("manim", installSet(16))
        self.assertIn("sympy", installSet(4))

    def test_on_demand_tools_are_not_installed_automatically(self):
        for toolId in onDemandTools:
            self.assertNotIn(toolId, installSet(16))
            self.assertTrue(isMathsTool(toolId))
        self.assertIn("sympy", installSet(16))

    def test_commands_per_system(self):
        parts = {item["id"]: item for item in toolComponents(mathsOnly=True)}
        self.assertEqual(planFor(parts["tool:ffmpeg"], env("macos", ["brew"]))["command"], "brew install ffmpeg")
        self.assertEqual(planFor(parts["tool:ffmpeg"], env("linux", ["apt"]))["command"],
                         "sudo apt-get install -y ffmpeg")
        self.assertIn("Gyan.FFmpeg", planFor(parts["tool:ffmpeg"], env("windows", ["winget"]))["command"])
        self.assertEqual(planFor(parts["tool:graphviz"], env("linux", ["dnf"], root=True))["command"],
                         "dnf install -y graphviz")
        self.assertIn("pip install", planFor(parts["tool:sympy"], env("macos", []))["command"])
        manim = planFor(parts["tool:manim"], env("macos", ["brew"]))["command"]
        self.assertIn("brew install cairo pkg-config", manim)
        self.assertFalse(planFor(parts["tool:typst"], env("macos", []))["available"])

    def test_command_flag(self):
        args = readArgs(["--tools", "maths", "--yes"])
        self.assertEqual(args.tools, "maths")
        self.assertTrue(args.yes)


if __name__ == "__main__":
    unittest.main()

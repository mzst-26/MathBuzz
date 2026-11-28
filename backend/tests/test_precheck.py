#the speed and battery check before a download
import subprocess
import unittest

from learnanything.install.precheck import megabits
from learnanything.install.precheck import parseBattery
from learnanything.install.precheck import readBattery


#a pretend pmset that answers with fixed text
def fakePmset(command, **options):
    text = "Now drawing from 'Battery Power'\n"
    text += " -InternalBattery-0 (id=1)\t64%; discharging; 4:10 remaining present: true\n"
    return subprocess.CompletedProcess(command, 0, text, "")


class TestPrecheck(unittest.TestCase):

    def testMegabits(self):
        self.assertEqual(megabits(10000000, 2), 40.0)
        self.assertIsNone(megabits(0, 2))

    def testBatteryText(self):
        self.assertEqual(parseBattery("x 80%; charging; 0:30 remaining"), {"percent": 80, "charging": True})
        self.assertEqual(parseBattery("x 100%; charged; 0:00"), {"percent": 100, "charging": True})
        self.assertIsNone(parseBattery("no battery here"))

    def testMacBattery(self):
        found = readBattery(run=fakePmset, system="Darwin")
        self.assertEqual(found, {"percent": 64, "charging": False})
        self.assertIsNone(readBattery(run=fakePmset, system="Windows"))

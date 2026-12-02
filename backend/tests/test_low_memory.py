#tests for the low memory switch, the env var wins and the total memory decides otherwise
import os
import unittest
from unittest import mock

from learnanything.mathbuzz import guard


#a fake psutil reading with a total memory in GB
def memoryGb(gb):
    reading = mock.Mock()
    reading.total = gb * 2**30
    return reading


class TestLowMemory(unittest.TestCase):

    def testEnvOnIsLow(self):
        with mock.patch.dict(os.environ, {"MATHBUZZ_LOW_MEMORY": "1"}):
            self.assertTrue(guard.lowMemory())

    def testEnvTrueAndOnAreLow(self):
        for value in ("true", "ON"):
            with mock.patch.dict(os.environ, {"MATHBUZZ_LOW_MEMORY": value}):
                self.assertTrue(guard.lowMemory())

    def testEnvOffIsNotLow(self):
        with mock.patch.dict(os.environ, {"MATHBUZZ_LOW_MEMORY": "0"}):
            self.assertFalse(guard.lowMemory())

    def testEnvFalseAndOffAreNotLow(self):
        for value in ("false", "off"):
            with mock.patch.dict(os.environ, {"MATHBUZZ_LOW_MEMORY": value}):
                self.assertFalse(guard.lowMemory())

    def testEnvOverridesMeasuredMemory(self):
        with mock.patch.dict(os.environ, {"MATHBUZZ_LOW_MEMORY": "0"}):
            with mock.patch("learnanything.mathbuzz.guard.psutil.virtual_memory", return_value=memoryGb(16)):
                self.assertFalse(guard.lowMemory())

    def testSixteenGbIsLow(self):
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("MATHBUZZ_LOW_MEMORY", None)
            with mock.patch("learnanything.mathbuzz.guard.psutil.virtual_memory", return_value=memoryGb(16)):
                self.assertTrue(guard.lowMemory())

    def testSixtyFourGbIsNotLow(self):
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("MATHBUZZ_LOW_MEMORY", None)
            with mock.patch("learnanything.mathbuzz.guard.psutil.virtual_memory", return_value=memoryGb(64)):
                self.assertFalse(guard.lowMemory())

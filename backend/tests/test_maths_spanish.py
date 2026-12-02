#tests that Spanish maths requests are accepted and that other Spanish requests are still refused
import unittest

from learnanything.assistants import select

acceptedRequests = ["ecuaciones de segundo grado", "derivadas e integrales", "matrices y vectores",
                    "probabilidad y estadistica", "fracciones", "logaritmos"]
rejectedRequests = ["historia de roma", "recetas de cocina"]


class TestMathsSpanish(unittest.TestCase):

    #spanish maths requests are accepted by the same check the api uses
    def testAcceptsSpanishMaths(self):
        for text in acceptedRequests:
            self.assertTrue(select.mathsRequest(text), text)

    #spanish requests that are not maths are still refused
    def testRejectsSpanishNonMaths(self):
        for text in rejectedRequests:
            self.assertFalse(select.mathsRequest(text), text)


if __name__ == "__main__":
    unittest.main()

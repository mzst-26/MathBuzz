#a stand in for manim in the tests, scenes count their plays and redraw functions are called once
from unittest import mock

played = []


#the base of every template scene
class Scene:

    def __init__(self):
        self.camera = mock.MagicMock()

    def play(self, *animations, **options):
        if not animations:
            raise ValueError("play needs at least one animation")
        played.append(len(animations))

    def wait(self, *args, **options):
        return None

    def add(self, *items):
        return None

    def remove(self, *items):
        return None


#a number that animations can change
class ValueTracker:

    def __init__(self, value=0.0):
        self.value = value
        self.animate = mock.MagicMock()

    #rule 0: the manim method name
    def get_value(self):
        return self.value

    #rule 0: the manim method name
    def set_value(self, value):
        self.value = value
        return self


#the real manim calls the function every frame, the stub calls it once so its code runs
#rule 0: the name of the manim function this stands in for
def always_redraw(fn):
    fn()
    return mock.MagicMock()


#every other manim name is a mock
def __getattr__(name):
    return mock.MagicMock(name=name)

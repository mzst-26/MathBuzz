#a stand in for blender python in the tests, every call is accepted and recorded by mocks
from unittest import mock

context = mock.MagicMock()
data = mock.MagicMock()
ops = mock.MagicMock()
types = mock.MagicMock()
app = mock.MagicMock()
app.version = (4, 2, 0)


#every other name is a mock
def __getattr__(name):
    return mock.MagicMock(name=name)

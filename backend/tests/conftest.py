#the suite tests a big computer by default, low memory mode is tested on purpose in test_low_memory.py
import os

os.environ.setdefault("MATHBUZZ_LOW_MEMORY", "0")

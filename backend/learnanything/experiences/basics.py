#small helpers that clean the settings of an experience
import re


#a short text field, trimmed and cut
def short(v, n=200):
    if not isinstance(v, str):
        return ""
    return v.strip()[:n]


#a list of short texts with empty ones removed
def texts(v, most=12, n=120):
    out = []
    if not isinstance(v, list):
        return out
    for x in v[:most]:
        s = short(x, n)
        if s:
            out.append(s)
    return out


#a number held inside a range, or the default when it is missing
def number(v, low, high, default):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    if v < low:
        return low
    if v > high:
        return high
    return v


#a note name like C4 or F#3, None when it is not one
def noteName(v):
    s = short(v, 4)
    m = re.fullmatch(r"([A-G]#?)([1-7])", s)
    if not m:
        return None
    return s

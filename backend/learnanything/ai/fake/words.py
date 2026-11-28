#word helpers shared by the fake responders
import hashlib
import re

import numpy

wordPattern = re.compile(r"[a-zA-Z][a-zA-Z\-]{2,}")
markerPattern = re.compile(r"<<<([A-Z]+-[0-9a-f]{8})\n(.*?)\n\1>>>", re.S)
stopText = """the and for with that this from are was were what how why which into your you about their there
have has had not but can will would should could also than then them they these those when where while been being
student students concept concepts learning learn material section sections reply json schema object exactly
match prose code fences goal level key keys name names explain explanation understand questions question"""
stopWords = set(stopText.split())


#sort key for word counts, most first then by the word
def countOrder(pair):
    return (-pair[1], pair[0])


#the most frequent words of a text that are not stop words
def keywords(text, n=8):
    counts = {}
    for word in wordPattern.findall(text):
        low = word.lower()
        if low in stopWords:
            continue
        counts[low] = counts.get(low, 0) + 1
    pairs = sorted(counts.items(), key=countOrder)
    words = []
    for pair in pairs[:n]:
        words.append(pair[0])
    return words


#the text inside the first fence markers, or the whole text
def betweenMarkers(text):
    match = markerPattern.search(text)
    if match:
        return match.group(2)
    return text


#a cheap embedding made from hashed words
def hashEmbed(text, dim=256):
    vector = numpy.zeros(dim, dtype=numpy.float32)
    for word in wordPattern.findall(text.lower()):
        h = int(hashlib.md5(word.encode()).hexdigest()[:8], 16)
        if (h >> 9) & 1:
            vector[h % dim] += 1.0
        else:
            vector[h % dim] -= 1.0
    norm = numpy.linalg.norm(vector)
    if norm:
        vector = vector / norm
    return vector.tolist()

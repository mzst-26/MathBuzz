#the local media library, pictures and sounds saved once and served from this computer
import json
import re
import threading

from ..core.ids import newId

lock = threading.Lock()
idPattern = re.compile(r"m_[a-z0-9]{6,40}")
fileTypes = {"image/png": ".png", "image/jpeg": ".jpg", "image/svg+xml": ".svg", "image/webp": ".webp",
             "audio/mpeg": ".mp3", "audio/ogg": ".ogg", "audio/wav": ".wav"}
#licences that let a learner reuse a picture with credit
openLicences = ["cc0", "public domain", "pdm", "cc by", "cc-by", "cc by-sa", "cc-by-sa"]


#the folder of the library
def mediaDir(settings):
    folder = settings.dataDir / "media"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


#every saved item
def loadIndex(settings):
    path = mediaDir(settings) / "index.json"
    if not path.exists():
        return []
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if not isinstance(items, list):
        return []
    return items


#write the index back
def saveIndex(settings, items):
    path = mediaDir(settings) / "index.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, indent=1), encoding="utf-8")
    tmp.replace(path)


#true when a licence name is one of the open ones
def isOpenLicence(name):
    s = (name or "").lower().strip()
    #non commercial and no derivatives licences are not reusable in a lesson
    for bad in ("-nc", " nc", "-nd", " nd"):
        if bad in s:
            return False
    for ok in openLicences:
        if s.startswith(ok):
            return True
    return False


#save bytes as a new item, the credit and licence stay with it
def saveItem(settings, data, mediaType, title, credit, licence, source, tags):
    if mediaType not in fileTypes:
        return None
    if not isOpenLicence(licence) and licence != "own":
        return None
    with lock:
        items = loadIndex(settings)
        for it in items:
            if source and it.get("source") == source:
                return it
        itemId = "m_" + newId().replace("-", "").lower()[:24]
        name = itemId + fileTypes[mediaType]
        (mediaDir(settings) / name).write_bytes(data)
        kind = "image"
        if mediaType.startswith("audio/"):
            kind = "audio"
        item = {"id": itemId, "file": name, "type": mediaType, "kind": kind, "title": title[:160],
                "credit": credit[:240], "licence": licence[:60], "source": source[:400], "tags": tags[:12]}
        items.append(item)
        saveIndex(settings, items)
    return item


#the words of a text for a simple search
def wordsOf(s):
    return set(re.findall(r"[a-z0-9]{3,}", (s or "").lower()))


#the score of a scored pair, for sorting
def scoreOf(pair):
    return -pair[0]


#saved items that match a query, best first
def searchLibrary(settings, query, kind="image", most=8):
    want = wordsOf(query)
    scored = []
    for it in loadIndex(settings):
        if kind and it.get("kind") != kind:
            continue
        have = wordsOf(it.get("title", "") + " " + " ".join(it.get("tags", [])))
        hit = len(want & have)
        if hit:
            scored.append((hit, it))
    scored.sort(key=scoreOf)
    out = []
    for hit, it in scored[:most]:
        out.append(publicItem(it))
    return out


#what the browser and the model see of an item
def publicItem(it):
    return {"id": it["id"], "src": "/api/media/file/" + it["id"], "title": it.get("title", ""),
            "credit": it.get("credit", ""), "licence": it.get("licence", ""), "kind": it.get("kind", "image")}


#the file of an item, None when the id is not a saved item
def itemFile(settings, itemId):
    if not idPattern.fullmatch(itemId or ""):
        return None, None
    for it in loadIndex(settings):
        if it["id"] == itemId:
            path = mediaDir(settings) / it["file"]
            if path.exists():
                return path, it["type"]
    return None, None

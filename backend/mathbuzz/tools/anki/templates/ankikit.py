#shared pieces of the anki templates, the note types, html helpers and the deck builder
import hashlib
import html
import json
import os
import re

import genanki

#the css every note type shares
cardCss = """.card { font-family: -apple-system, Helvetica, Arial, sans-serif; font-size: 20px; text-align: center;
  color: #1e293b; background: #ffffff; padding: 12px; }
.front, .back { margin: 8px 0; }
.source, .hint, .extra { font-size: 13px; color: #64748b; margin-top: 10px; }
.label { font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; }
pre { text-align: left; background: #f1f5f9; padding: 10px; border-radius: 6px; font-size: 15px; overflow-x: auto; }
.occ { position: relative; display: inline-block; }
.occ img { max-width: 100%; display: block; }
.wrong { color: #b91c1c; }
.right { color: #15803d; }
.cloze { font-weight: bold; color: #1d4ed8; }
"""

here = os.path.dirname(os.path.abspath(__file__))
clozePattern = re.compile(r"\[\[(.+?)\]\]")


#the note types of models.json, the model id never changes so an updated deck replaces its cards
def loadModelTable():
    path = os.path.join(os.path.dirname(here), "models.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


modelTable = loadModelTable()


#one genanki model for a note type of the table
def makeModel(name):
    spec = modelTable[name]
    fields = []
    for fieldName in spec["fields"]:
        fields.append({"name": fieldName})
    templates = []
    for card in spec["cards"]:
        templates.append({"name": card["name"], "qfmt": card["front"], "afmt": card["back"]})
    kind = genanki.Model.FRONT_BACK
    if spec.get("cloze"):
        kind = genanki.Model.CLOZE
    return genanki.Model(spec["id"], spec["name"], fields=fields, templates=templates, css=cardCss, model_type=kind)


#plain text made safe for a card, line breaks stay
def esc(text):
    return html.escape(str(text), quote=True).replace("\n", "<br>")


#a formula for the card, anki and the app both read the backslash round brackets form
def mathHtml(latex):
    return "\\(" + html.escape(str(latex), quote=False) + "\\)"


#code for the card in a monospace block
def codeHtml(code):
    return "<pre><code>" + html.escape(str(code), quote=False) + "</code></pre>"


#the cloze text, [[answer]] and [[answer::hint]] become numbered anki clozes
def clozeText(text):
    count = [0]
    safe = html.escape(str(text), quote=True).replace("\n", "<br>")

    #turn one marker into a cloze
    def replace(match):
        count[0] += 1
        parts = match.group(1).split("::", 1)
        if len(parts) == 2:
            return "{{c" + str(count[0]) + "::" + parts[0] + "::" + parts[1] + "}}"
        return "{{c" + str(count[0]) + "::" + parts[0] + "}}"

    return clozePattern.sub(replace, safe), count[0]


#the key of a media reference, the run file and the worker both use it
def refKey(ref):
    return json.dumps(ref, sort_keys=True)


#the media map written by the run file, reference key to a staged file
def loadMedia(workDir):
    path = os.path.join(workDir, "media.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


#the file name of a staged media file, as the card html names it
def mediaName(media, ref):
    return os.path.basename(media[refKey(ref)])


#an image tag for a media reference
def imageTag(media, ref):
    return "<img src=\"" + html.escape(mediaName(media, ref)) + "\">"


#the anki sound marker for a media reference
def soundTag(media, ref):
    return "[sound:" + mediaName(media, ref) + "]"


#a note for the plan of a template
def note(model, fields, key, tags=None):
    return {"model": model, "fields": fields, "key": str(key), "tags": list(tags or [])}


#the deck id from the module id and the deck name, stable between exports
def deckId(moduleId, deckName):
    digest = hashlib.sha1((moduleId + "|" + deckName).encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % (1 << 30) + (1 << 30)


#the number of cards one note makes
def cardCount(model, fields):
    spec = modelTable[model]
    if spec.get("cloze"):
        found = re.findall(r"\{\{c(\d+)::", fields[0])
        return len(set(found))
    return len(spec["cards"])


#write the package and a json copy of the notes, returns the summary
def writeDeck(plan, params, media, outDir):
    moduleId = params["moduleId"]
    deckName = params["deckName"]
    deck = genanki.Deck(deckId(moduleId, deckName), deckName)
    models = {}
    cards = 0
    files = []
    listing = []
    for item in plan["notes"]:
        name = item["model"]
        if name not in models:
            models[name] = makeModel(name)
        tags = list(params.get("tags", [])) + item["tags"]
        guid = genanki.guid_for(moduleId, name, item["key"])
        made = genanki.Note(model=models[name], fields=item["fields"], tags=tags, guid=guid)
        deck.add_note(made)
        cards += cardCount(name, item["fields"])
        listing.append({"model": name, "fields": item["fields"], "tags": tags})
    for key in plan.get("media", []):
        staged = media.get(key)
        if staged and staged not in files:
            files.append(staged)
    package = genanki.Package(deck)
    #rule 0: genanki reads the media_files attribute
    package.media_files = files
    package.write_to_file(os.path.join(outDir, "deck.apkg"))
    with open(os.path.join(outDir, "cards.json"), "w", encoding="utf-8") as f:
        json.dump({"deck": deckName, "notes": listing}, f, ensure_ascii=False)
    return {"deck": deckName, "notes": len(plan["notes"]), "cards": cards, "media": len(files),
            "models": sorted(models)}

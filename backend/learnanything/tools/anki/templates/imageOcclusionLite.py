#label a diagram, a box hides one label on the front and is outlined on the back


#the image reference of the call
def refs(p):
    return [p["image"]]


#the guid keys of the cards, the title and the label
def keys(p):
    found = []
    for region in p["regions"]:
        found.append(p["title"] + "|" + region["label"])
    return found


#a region must stay inside the picture
def problems(p):
    found = []
    for region in p["regions"]:
        if region["x"] + region["w"] > 100 or region["y"] + region["h"] > 100:
            found.append("the box for " + region["label"] + " leaves the picture, x + w and y + h must be at most 100")
    return found


#the css of one box in percent of the picture
def boxStyle(region, fill):
    place = f"left:{region['x']}%;top:{region['y']}%;width:{region['w']}%;height:{region['h']}%;"
    return "position:absolute;" + place + fill


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    image = kit.imageTag(media, p["image"])
    for i in range(len(p["regions"])):
        region = p["regions"][i]
        mask = "<div style=\"" + boxStyle(region, "background:#f59e0b;border:2px solid #b45309;") + "\"></div>"
        outline = "<div style=\"" + boxStyle(region, "border:3px solid #16a34a;") + "\"></div>"
        fields = [kit.esc(p["title"]), image, mask, outline, kit.esc(region["label"]), kit.esc(region.get("hint", ""))]
        notes.append(kit.note("imageOcclusion", fields, names[i]))
    return {"notes": notes, "media": [kit.refKey(p["image"])]}

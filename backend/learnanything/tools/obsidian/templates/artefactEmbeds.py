#a note that embeds pictures made by earlier tool runs, the files are copied into the vault attachments


#the references of the pictures
def refs(p):
    found = []
    for figure in p["figures"]:
        found.append(figure["image"])
    return found


#the captions of a call
def names(p):
    found = []
    for figure in p["figures"]:
        found.append(figure["caption"])
    return found


#the notes of the template, the attachment name comes from the staged file
def build(p, kit, media):
    plan = kit.newPlan()
    figures = []
    for i in range(len(p["figures"])):
        figure = p["figures"][i]
        staged = media[kit.refKey(figure["image"])]
        figures.append({"attachment": staged.split("/")[-1], "caption": figure["caption"], "source": staged})
    kit.figuresNote(plan, p["moduleTitle"], p["unitTitle"], figures, p["date"])
    return plan

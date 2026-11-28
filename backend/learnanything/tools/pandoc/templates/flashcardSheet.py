#printable flashcards, a table with the question on the left and the answer on the right to fold or cut


#the job of the template
def build(p, kit):
    rows = [["Question", "Answer"]]
    for card in p["cards"]:
        rows.append([card["front"], card["back"]])
    parts = [kit.table(rows)]
    return kit.job("cards", kit.esc(p["title"]), parts, "", kit.esc(p["date"]))

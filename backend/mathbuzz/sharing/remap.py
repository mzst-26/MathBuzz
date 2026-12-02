#gives the ids inside an imported page their new database ids, a package can never choose a database id


#a page with every package id replaced by the id in the maps, the page is changed in place
def remapPage(page, maps):
    for sec in page.get("sections", []):
        source = sec.get("source")
        if isinstance(source, dict):
            source["document_id"] = None
        for q in sec.get("questions") or []:
            remapQuestion(q, maps)
        for step in sec.get("steps", []):
            if step.get("concept_id"):
                step["concept_id"] = maps["concepts"].get(step["concept_id"])
            for block in step.get("blocks", []):
                if isinstance(block.get("question"), dict):
                    remapQuestion(block["question"], maps)
                ex = block.get("exercise")
                if isinstance(ex, dict):
                    ex["id"] = maps["exercises"][ex["id"]]
                    ex["concept_id"] = maps["concepts"].get(ex.get("concept_id") or "", "")
    return page


#a public question of a page
def remapQuestion(q, maps):
    q["id"] = maps["questions"][q["id"]]
    q["concept_id"] = maps["concepts"].get(q.get("concept_id") or "", "")

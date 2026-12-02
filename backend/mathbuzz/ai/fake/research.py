#fake replies of the research sufficiency check, the coordinator adds "research" to areaNames in provider.py


#the check says not enough when the request contains the word obscure, and asks two questions
def researchCheck(request):
    user = request["user"].lower()
    if "obscure" in user:
        return {"enough": False, "confident": [], "needsSources": ["the whole topic"],
                "questions": ["Which book or course is this from?", "What should you be able to do afterwards?"],
                "suggestUrls": ["https://en.wikipedia.org/wiki/Obscure_topic"]}
    return {"enough": True, "confident": ["the basics"], "needsSources": [], "questions": [], "suggestUrls": []}


responders = {"ResearchCheck": researchCheck}

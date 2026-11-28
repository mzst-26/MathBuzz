#the small sufficiency check, the model says what it is sure of and what needs sources, it never writes content here
from ..ai.errors import AIUnavailable
from ..ai.fence import fence
from ..ai.fence import untrustedRule
from ..ai.providers import ChatMessage

checkSchema = {
    "title": "ResearchCheck",
    "type": "object",
    "properties": {
        "enough": {"type": "boolean"},
        "confident": {"type": "array", "items": {"type": "string", "maxLength": 160}, "maxItems": 8, "default": []},
        "needsSources": {"type": "array", "items": {"type": "string", "maxLength": 160}, "maxItems": 8,
                         "default": []},
        "questions": {"type": "array", "items": {"type": "string", "maxLength": 240}, "maxItems": 5, "default": []},
        "suggestUrls": {"type": "array", "items": {"type": "string", "maxLength": 300}, "maxItems": 4, "default": []},
    },
    "required": ["enough"],
}
systemText = ("You decide whether a course can be written reliably. Say what you are confident about from your own "
              "knowledge, which parts need a source, and ask the learner short questions when you cannot tell what "
              "they need. Never invent facts. Be strict: enough is true only when the topic is well established "
              "knowledge you know well. If you name web pages, give only addresses you are sure exist. "
              + untrustedRule)


#the messages of the check, evidence holds the titles and a short excerpt of what was found
def checkMessages(request, evidence, prefs):
    wrapped, tag = fence(request, "REQUEST")
    lines = ["EVIDENCE: " + str(len(evidence))]
    for item in evidence:
        lines.append("- " + item["title"][:100] + ": " + item["excerpt"][:160])
    level = ""
    if prefs:
        level = str(prefs.get("level") or "")
    note = ""
    if level:
        note = f"Learner level: {level}\n"
    user = f"{note}Request:\n{wrapped}\n" + "\n".join(lines)
    return [ChatMessage("system", systemText), ChatMessage("user", user)]


#ask the model, a failed check is answered as not enough so nothing is ever assumed
async def askCheck(ctx, request, evidence, prefs):
    messages = checkMessages(request, evidence, prefs)
    try:
        reply = await ctx.router.askJson("check", checkSchema, messages, maxTokens=500)
    except AIUnavailable:
        return {"enough": False, "confident": [], "needsSources": [], "questions": [], "suggestUrls": [],
                "failed": True}
    reply["failed"] = False
    return reply


#questions for the learner when the model gave none, they ask for what a course needs
def fallbackQuestions(request):
    topic = request.strip()[:80]
    return [f"Can you share notes, a syllabus or a reading list for {topic}?",
            "What do you already know about it, and what should the course let you do?",
            "Is there a book, a site or a lecture you want the course to follow?"]

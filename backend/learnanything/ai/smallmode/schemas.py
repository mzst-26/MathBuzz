#the tiny output shapes of the micro tasks, one small object each so a sub 1B model fills one thing at a time
from ..page_schema import choice
from ..page_schema import objectOf
from ..page_schema import text


#a list of exactly n texts
def textsOf(n):
    return {"type": "array", "items": text(), "minItems": n, "maxItems": n}


smallTextSchema = objectOf({"text": text()}, ["text"], "SmallText")
smallTitleSchema = objectOf({"title": text()}, ["title"], "SmallTitle")
smallSummarySchema = objectOf({"summary": text()}, ["summary"], "SmallSummary")
smallIdeasSchema = objectOf({"key_ideas": {"type": "array", "items": text(), "minItems": 2, "maxItems": 5}},
                            ["key_ideas"], "SmallIdeas")
smallQuestionSchema = objectOf({"prompt": text(), "correct": text(), "why_right": text()},
                               ["prompt", "correct", "why_right"], "SmallQuestion")
smallWrongSchema = objectOf({"wrong": textsOf(3), "wrong_why": textsOf(3)}, ["wrong", "wrong_why"], "SmallWrong")
smallPickSchema = objectOf({"choice": choice(["A", "B", "C", "D"])}, ["choice"], "SmallPick")
smallWorkedSchema = objectOf({"text": text(), "expr": text()}, ["text", "expr"], "SmallWorked")
#an explain it back verdict, the learner text is judged against the key ideas one idea at a time
smallCoverSchema = objectOf({"covered": choice(["yes", "no"])}, ["covered"], "SmallCover")

microSchemas = {"text": smallTextSchema, "title": smallTitleSchema, "summary": smallSummarySchema,
                "ideas": smallIdeasSchema, "question": smallQuestionSchema, "wrong": smallWrongSchema,
                "pick": smallPickSchema, "worked": smallWorkedSchema, "cover": smallCoverSchema}

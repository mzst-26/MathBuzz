#one sentence socratic hints from a small local ollama model, with a canned fallback
import os
import re
import threading
import time

import httpx

from learnanything.mathbuzz import diagnostic, guard, store

base = "http://127.0.0.1:11434"
preferred = ("qwen3:1.7b", "qwen3:0.6b", "qwen3.5:4b", "qwen2.5:7b")
timeoutS = 25
languages = {"en": "English", "es": "Spanish"}
_model = None
#only one hint runs at a time, so a weak laptop never loads two requests at once
_ollamaLock = threading.Lock()


#the model to use, an env override or the first installed of the preferred list
def pickModel(refresh=False):
    global _model
    forced = os.environ.get("MATHBUZZ_HINT_MODEL")
    if forced:
        return forced
    if _model is not None and not refresh:
        return _model
    names = set()
    try:
        tags = httpx.get(f"{base}/api/tags", timeout=5).json()
        names = {m.get("name") for m in tags.get("models", [])}
    except Exception:
        return None
    for name in preferred:
        if name in names:
            _model = name
            return name
    return None


def systemPrompt(lang):
    return ("You are a kind maths tutor for a foundation-year student. Give exactly ONE short Socratic hint "
            "(one sentence) that helps them find their mistake or the next step. Never state the final answer "
            f"or any number that is the answer. Reply in {languages.get(lang, 'English')} only.")


#true when the hint gives the answer away
def leaks(hint, answer):
    text = hint.lower().replace(" ", "")
    ans = str(answer).lower().replace(" ", "").replace("**", "^").replace("*", "")
    if not ans:
        return False
    if re.fullmatch(r"-?\d+(\.\d+)?", ans):
        return re.search(rf"(?<![\d.]){re.escape(ans)}(?![\d]|\.\d)", text) is not None
    return ans in text


def clean(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    return text.replace("\n", " ")


weakBelow = 0.6


#the learner's weakest known prerequisite of the question's skill under 0.6 mastery, or None
def weakPrereq(question, lang="en"):
    try:
        skills = diagnostic.skillsById()
        mastery = store.load().get("mastery", {})
        weak = [(mastery[s], s) for s in skills.get(question["skill"], {}).get("prereqs", [])
                if s in mastery and s in skills and mastery[s] < weakBelow]
        if not weak:
            return None
        sid = min(weak)[1]
        return {"skill": sid, "title": skills[sid]["title"].get(lang) or skills[sid]["title"]["en"]}
    except Exception:
        return None


#hint for a wrong answer, returns hint, model, ms and source
def makeHint(question, learnerAnswer, lang="en", canned=""):
    start = time.time()
    lang = lang if lang in languages else "en"
    prompt = question["prompt"][lang]
    canned = canned or question["hint"][lang]
    model = None
    ok, reason = guard.canRunModel()
    if not ok:
        return {"hint": canned, "model": None, "ms": int((time.time() - start) * 1000), "source": "canned",
                "reason": reason}
    try:
        model = pickModel()
        if model is None:
            raise RuntimeError("no model")
        prereq = weakPrereq(question, lang)
        user = f"Question: {prompt}\nThe student answered: {learnerAnswer}\nGive one Socratic hint."
        if prereq:
            user += (f"\nThis student is shaky on {prereq['title']}; connect the hint to it "
                     "(anchor the hint on that earlier idea).")
        body = {"model": model, "stream": False, "think": False,
                "messages": [{"role": "system", "content": systemPrompt(lang)}, {"role": "user", "content": user}],
                "options": {**guard.modelOptions(), "temperature": 0.3, "num_predict": 80},
                "keep_alive": "2m"}
        with _ollamaLock:
            reply = httpx.post(f"{base}/api/chat", json=body, timeout=timeoutS).json()
        hint = clean(reply["message"]["content"])
        if not hint or leaks(hint, question["answer"]):
            raise ValueError("unusable hint")
        out = {"hint": hint, "model": model, "ms": int((time.time() - start) * 1000), "source": "model"}
        if prereq:
            out["prereq"] = prereq
        return out
    except Exception:
        return {"hint": canned, "model": model, "ms": int((time.time() - start) * 1000), "source": "canned"}

#the check kinds a profile may ask for and the place where other packages plug in their verifiers

#how a check is marked, auto by code, rubric by two model samples, model by one judge, none when it is not scored
verifyModes = ["auto", "rubric", "model", "none"]


#one check kind with how it is verified, which tool it needs and whether a renderer exists yet
def checkEntry(summary, verify, tool, ready):
    return {"summary": summary, "verify": verify, "tool": tool, "ready": ready}


#every check kind, ready means the app can already render and mark it, see docs/research/ASSISTANTS.md 12.2
checkKindTable = {
    "mcq": checkEntry("multiple choice with misconception distractors", "auto", "", True),
    "numeric": checkEntry("a number checked by the safe evaluator with a tolerance", "auto", "", True),
    "short": checkEntry("a short answer marked against key points", "model", "", True),
    "explain-back": checkEntry("the student explains the step in their own words", "model", "", True),
    "exercise": checkEntry("code run against hidden tests in the sandbox", "auto", "", True),
    "order": checkEntry("put steps, proof blocks or events in order, partial credit", "auto", "", False),
    "expression": checkEntry("an expression equal to the key by SymPy or at random points", "auto", "sympy", False),
    "spot-error": checkEntry("click the wrong line of a worked example", "auto", "", False),
    "quantity": checkEntry("a value with a unit, converted then compared", "auto", "sympy", False),
    "predict": checkEntry("a prediction before the reveal, recorded not scored", "none", "", False),
    "parsons": checkEntry("order code lines with distractors", "auto", "", False),
    "predict-output": checkEntry("type what the code prints, compared with a sandbox run", "auto", "", False),
    "trace": checkEntry("fill a variable trace table", "auto", "", False),
    "fix-the-bug": checkEntry("an exercise whose starter code has one planted bug", "auto", "", False),
    "smiles": checkEntry("a molecule compared by canonical SMILES", "auto", "rdkit", False),
    "balance": checkEntry("equation coefficients checked by element conservation", "auto", "sympy", False),
    "label": checkEntry("name or place parts of a diagram", "auto", "", False),
    "concept-map": checkEntry("link terms, compared with required edges", "auto", "", False),
    "cloze": checkEntry("fill the missing word, accent tolerant", "auto", "", False),
    "dictation": checkEntry("type the sentence you hear, word diff", "auto", "", False),
    "speak": checkEntry("say a sentence, reported as understood or not", "auto", "whisper", False),
    "write": checkEntry("a free sentence with grammar check and a rubric", "rubric", "languagetool", False),
    "rubric": checkEntry("a three level analytic rubric per criterion", "rubric", "", False),
    "summary": checkEntry("key ideas found in a summary", "model", "", False),
    "sentence-combine": checkEntry("combine sentences, several answers accepted", "model", "", False),
    "source-analysis": checkEntry("sourcing, context, close reading and corroboration", "rubric", "", False),
    "argument-map": checkEntry("claim, reason and objection tree", "rubric", "", False),
    "map-click": checkEntry("click the place on a map", "auto", "leaflet", False),
    "ear": checkEntry("hear an interval, chord or cadence and name it", "auto", "abcjs", False),
    "notate": checkEntry("write the notes you hear or see", "auto", "abcjs", False),
    "rhythm-tap": checkEntry("tap a rhythm, onsets compared with a tolerance", "auto", "", False),
    "sing-pitch": checkEntry("sing a note, compared in cents", "auto", "", False),
    "self-critique": checkEntry("describe, analyse, interpret and one next step on your own work", "rubric", "", False),
    "blender-params": checkEntry("set template parameters to match a target render", "auto", "blender", False),
    "curve-shift": checkEntry("choose which curve moves and which way", "auto", "", False),
    "decision-memo": checkEntry("a recommendation with evidence, risks and alternatives", "rubric", "", False),
    "exam-question": checkEntry("a question with marks marked against a mark scheme", "rubric", "", False),
}

#verifier functions other packages plug in, by check kind
verifiers = {}


#true when the check kind is known
def knownKind(kind):
    return kind in checkKindTable


#the entry of a check kind, or None with a message when it is unknown
def describeCheck(kind):
    entry = checkKindTable.get(kind)
    if entry is None:
        print(f"Unknown check kind {kind}")
        return None
    return entry


#plug in the function that marks one check kind, it takes the check and the answer and returns a verdict dict
def registerVerifier(kind, verifier):
    if not knownKind(kind):
        print(f"Cannot register a verifier for unknown check kind {kind}")
        return False
    verifiers[kind] = verifier
    return True


#the verifier of a check kind, None when nobody plugged one in yet
def verifierFor(kind):
    return verifiers.get(kind)


#the kinds the app can render and mark today
def readyKinds():
    kinds = []
    for kind in checkKindTable:
        if checkKindTable[kind]["ready"] or kind in verifiers:
            kinds.append(kind)
    return kinds

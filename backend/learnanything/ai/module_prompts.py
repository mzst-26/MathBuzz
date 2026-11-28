#the prompts that write a module, the teaching strategy is the content guide of the study hub
from .fence import fence
from .fence import untrustedRule
from .module_drafts import teachingKinds
from .module_rules import teachingRules
from .module_rules import visualRules
from .providers import ChatMessage
from ..experiences.registry import experienceRule

#the shape of each kind of section, told to the model
sectionShapes = {
    "teach": "2-3 steps with a check every 1-2 steps; a panel visual that shows the section's idea.",
    "toolkit": "2-3 short steps that pre-teach the maths or vocabulary, with checks; a panel (table, cards or plot).",
    "code": "1-3 steps: what the code does, the code block with highlight and notes per line group, a warn with a "
            "common mistake, then an exercise block (write it yourself: starter with TODO, solution, tests). "
            "Panel: a code visual with 2-6 stages, or process steps.",
    "connections": "1-3 steps linking the unit to the goals: goal blocks saying what to do and what earns marks "
                   "(never the assessed answer), and a check.",
}


#facts about the module and unit, partly from documents and the request of the student, fenced as data
def moduleContext(module, unit=None):
    lines = [f"Module: {module['title']}", f"Student level: {module.get('level') or 'unknown'}",
             f"Student's request: {module.get('goal', '')[:600]}"]
    if unit:
        lines.append(f"Unit {unit['position']}: {unit['title']} ({unit['kind']})")
        lines.append(f"Unit summary: {unit['summary']}")
    if module.get("goals"):
        lines.append("Goals: " + "; ".join(module["goals"])[:600])
    return fence("\n".join(lines), "MODULE")[0]


#one line per concept with its misconceptions
def conceptLines(concepts):
    out = []
    for c in concepts:
        mis = ""
        if c.get("misconceptions"):
            mis = "; misconceptions: " + "; ".join(c.get("misconceptions", [])[:3])
        out.append(f"- {c['key']}: {c['name']}. {c.get('summary', '')}{mis}")
    return "\n".join(out) or "(none)"


#the rule about code for this module
def codeRule(codeLanguage):
    if not codeLanguage:
        return "This subject has no code: do not add code or exercise blocks unless the section is about code."
    return (f"Code language: {codeLanguage}. Show code in {codeLanguage} only, in small staged pieces, explained "
            f"line by line.")


#the system text of the blueprint call
blueprintSystem = (
    "You design a study module, like a university module with lecture-style units. Plan 5-8 units "
    "(at most 10) in teaching order, each a 30-60 minute lecture page or a hands-on lab; follow the "
    "materials' order when there are materials, and point each unit at the document and page range "
    "it follows. Each unit teaches 2-5 concepts (key, name, one-sentence summary, prerequisites by "
    "key, 1-3 concrete misconceptions real learners hold). Goals are what the student is working "
    "towards (coursework, exam, project) ONLY if the request or materials mention them. Never "
    "invent goals, dates or weights: only include what the student or the materials state; if they "
    "state none, give one milestone goal in the student's own words, with no date. Link units to "
    "the goals they feed. Each concept is a distinct idea: never split one idea into '<X> "
    "implementation', '<X> usage', '<X> convergence' or '<X> basics'. A misconception is a concrete "
    "wrong belief a learner really holds (good example from another field: 'Thinks a heavier object "
    "falls faster in a vacuum'); never write 'X is not important', 'X is not used' or a negation of "
    "the summary; leave the list empty if you know none. code_language: the student's preference if given ('none' "
    "means no code at all: leave it empty), else the language the materials use, else python when the subject "
    "involves programming, else empty. UK English. ")


#the messages of the blueprint call, docs are index, filename, title, pages, summary and headings
def blueprintMessages(request, prefs, docs, today):
    req = fence(request, "REQUEST")[0]
    if docs:
        parts = []
        for d in docs:
            heads = []
            for heading, page in d["headings"][:30]:
                if page:
                    heads.append(f"{heading} (p. {page})")
                else:
                    heads.append(heading)
            parts.append(f"[{d['index']}] {d['filename']} ({d['pages']} pages). {d['summary']}\n"
                         f"Sections: {'; '.join(heads)}")
        material = fence("\n\n".join(parts)[:9000], "DOCUMENTS")[0]
        mat = f"\nThe student's materials (document index, pages, sections):\n{material}"
    else:
        mat = "\nNo materials were uploaded: plan from the request and general knowledge."
    given = []
    for k in prefs:
        if prefs[k]:
            given.append(f"{k}={prefs[k]}")
    pref = ", ".join(given) or "none"
    user = f"Today is {today}. Student preferences: {pref}.\nRequest:\n{req}{mat}\n\nDesign the module."
    return [ChatMessage("system", blueprintSystem + untrustedRule), ChatMessage("user", user)]


#the lines about the other units of the module, their concepts are not taught here
def otherUnitsText(module):
    others = []
    for u in module.get("other_units") or []:
        if u.get("concepts"):
            others.append(u)
    if not others:
        return ""
    lines = []
    for u in others[:12]:
        names = []
        for c in u["concepts"][:6]:
            names.append(str(c)[:60])
        lines.append(f"- taught in unit {u['position']} ({str(u['title'])[:80]}): " + ", ".join(names))
    fenced = fence("\n".join(lines), "OTHER_UNITS")[0]
    return ("\nThe OTHER units of this module teach these concepts. Do not teach them here: no section about them; "
            "only mention one in a single sentence where this unit needs it:\n" + fenced)


outlineSystem = (
    "You plan one lecture page of a Study Hub module. Give the page a plain-words title and a lead, "
    "then 3-6 teaching sections in teaching order (kind teach for ideas, toolkit for maths or "
    "vocabulary needed first, code for a code walkthrough, connections for how the unit feeds the "
    "goals), then a cheatsheet section and a quiz section last. Each section heading states its "
    "point as a sentence. Give each section the concept keys it teaches, the source pages it draws "
    "on, a visual hint for its panel and 2-4 planned step titles (simple to hard). The sections are "
    "written one at a time later, each building on the ones before it, so order them so that every "
    "section only needs what earlier sections taught. ")


#the messages of the outline call of one unit
def outlineMessages(module, unit, concepts, sources, instructions="", codeLanguage=""):
    extra = ""
    if instructions:
        extra = f"\nThe student asked for these changes to this unit:\n{fence(instructions, 'STUDENT')[0]}"
    src = "\nNo source pages for this unit."
    if sources:
        src = f"\nSource overview for this unit:\n{sources}"
    src += otherUnitsText(module)
    user = (f"{moduleContext(module, unit)}\nConcepts in this unit (key: name):\n"
            f"{fence(conceptLines(concepts), 'CONCEPTS')[0]}{src}{extra}\n{codeRule(codeLanguage)}\n\nPlan the page.")
    return [ChatMessage("system", outlineSystem + untrustedRule), ChatMessage("user", user)]


#the sections before this one, as heading and summary when written
def earlierText(earlier):
    if not earlier:
        return ""
    lines = []
    for e in earlier:
        if isinstance(e, str):
            lines.append(e)
        elif e.get("written"):
            lines.append(f"{e['heading']}: {e.get('summary') or 'written'}"[:240])
        else:
            lines.append(f"{e['heading']} (planned, not written yet)"[:240])
    bullets = []
    for x in lines:
        bullets.append(f"- {x}")
    return ("\nAlready taught earlier on this page (build on it: refer back in a few words, e.g. \"as in the "
            "previous section\", and never teach it again):\n" + fence("\n".join(bullets), "EARLIER")[0])


#the headings after this section, not to be taught yet
def laterText(later):
    if not later:
        return ""
    bullets = []
    for h in later:
        bullets.append(f"- {h}"[:200])
    return ("\nComing next on this page (do not teach these yet; at most point forward in one sentence):\n"
            + fence("\n".join(bullets), "LATER")[0])


#the messages of one section, earlier is the sections before it and later the headings after it
def sectionMessages(module, unit, outline, section, concepts, passages, earlier, index, instructions="",
                    codeLanguage="", later=None, previousUnit="", brief=""):
    planLines = []
    for i in range(len(outline["sections"])):
        s = outline["sections"][i]
        planLines.append(f"{i + 1}. [{s['kind']}] {s['heading']}")
    plan = "\n".join(planLines)
    prev = ""
    if previousUnit:
        prev = f"\nThe previous unit taught:\n{fence(previousUnit[:1200], 'PREVIOUS_UNIT')[0]}"
    extra = ""
    if instructions:
        extra = f"\nThe student asked for these changes:\n{fence(instructions, 'STUDENT')[0]}"
    src = ("\nNo source passages match this section: teach from general knowledge and say \"beyond your materials\" "
           "once.")
    if passages:
        src = f"\nSource passages (cite as [p. N]):\n{passages}"
    kind = section["kind"]
    shape = sectionShapes.get(kind, "2-4 steps.")
    planned = section.get("steps") or []
    stepsLine = ""
    if planned:
        titles = []
        for t in planned[:4]:
            titles.append(str(t)[:120])
        stepsLine = "\nPlanned steps (follow them unless one is wrong): " + "; ".join(titles)
    focus = section.get("focus") or section.get("lead", "")
    keys = ", ".join(section.get("concepts", []))
    user = (f"{moduleContext(module, unit)}\nPage: {outline['title']}\nPage plan:\n{plan}\n\n"
            f"Write section {index + 1}.\nSection kind: {kind}\nSection id: {section['id']}\n"
            f"Heading: {section['heading']}\nFocus: {focus}\n"
            f"Visual hint: {section.get('visual_hint', '')}\nConcept keys: {keys}\n"
            f"Concepts:\n{fence(conceptLines(concepts), 'CONCEPTS')[0]}{stepsLine}{prev}{earlierText(earlier)}"
            f"{laterText(later)}{src}{extra}\n\n{codeRule(codeLanguage)}\nShape: {shape}\nAlso give `summary`: one "
            f"sentence saying what this section taught.")
    #teaching sections are offered a hands on widget that suits the subject
    if brief:
        user += "\n" + brief
    elif kind in ("teach", "toolkit"):
        subject = module["title"] + " " + module.get("goal", "")[:200]
        user += "\n" + experienceRule(subject, section["heading"])
    system = teachingRules + "\n" + visualRules + "\n" + untrustedRule
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the messages of the cheat sheet of a unit
def cheatsheetMessages(module, unit, outline, concepts):
    heads = []
    for s in outline["sections"]:
        if s["kind"] in teachingKinds:
            heads.append(f"- {s['heading']}")
    system = ("You write the cheat sheet of a lecture page: the 5-10 formulas or facts to remember, as a table with "
              "columns like Idea | Formula or fact | Use it when. Maths in $...$. UK English, short cells. "
              + untrustedRule)
    user = (f"{moduleContext(module, unit)}\nThe page taught:\n{chr(10).join(heads)}\nConcepts:\n"
            f"{fence(conceptLines(concepts), 'CONCEPTS')[0]}\n\nWrite the cheat sheet.")
    return [ChatMessage("system", system), ChatMessage("user", user)]


quizSystem = (
    "You write the end-of-page quiz of a lecture page. Interleave: mix the concepts and mix types "
    "(compute, interpret, choose-the-method, spot-the-error). mcq: 4 options, exactly one correct, "
    "each wrong option produced by a named misconception (in its misconception field), similar "
    "lengths, no 'all of the above'; numeric: a single number; short: a 1-4 point rubric. Use $...$ "
    "for maths. Explanations show the reasoning step by step. UK English. ")


#the messages of the end of page quiz
def unitQuizMessages(module, unit, concepts, sources, n, avoid):
    names = []
    mis = []
    for c in concepts:
        names.append(c["name"])
        mis.extend(c.get("misconceptions", []))
    mis = mis[:6]
    misText = ""
    if mis:
        misText = "Known misconceptions (write distractors from these):\n- " + "\n- ".join(mis)
    av = ""
    if avoid:
        cut = []
        for a in avoid[-10:]:
            cut.append(a[:120])
        av = "\nDo not repeat these questions:\n- " + "\n- ".join(cut)
    src = ""
    if sources:
        src = f"\nGround the questions in this material:\n{sources}"
    user = (f"{moduleContext(module, unit)}\nConcept: {', '.join(names)} — the concepts of this unit.\n"
            f"Write {n} varied questions covering different concepts.\n{misText}{av}{src}")
    return [ChatMessage("system", quizSystem + untrustedRule), ChatMessage("user", user)]


editSystem = (
    "You are the creator of a study module. The student asks you to change the module. Choose ONE "
    "action: add_unit (a new unit: title, summary, 1-4 concepts), remove_unit (unit number "
    "`unit`), update_unit (new title and/or summary for unit `unit`), regenerate_unit (rewrite unit "
    "number `unit` following `instructions`), regenerate_section (rewrite one section of unit "
    "`unit`: `section` is its id or label), add_goal (title, goal_kind, goal_due YYYY-MM-DD, summary), "
    "update_goal (goal number `goal`: new title, goal_due or goal_kind), remove_goal (goal `goal`), "
    "set_pref (pref_key code_language or level, pref_value), rename_module (title), or answer (a "
    "question about the module, no change). Write a short reply saying what you will do. ")


#the messages of the creator, one edit chosen from the request of the student
def editMessages(outlineText, request):
    wrapped = fence(outlineText, "MODULE")[0]
    req = fence(request, "STUDENT")[0]
    return [ChatMessage("system", editSystem + untrustedRule),
            ChatMessage("user", f"The module now:\n{wrapped}\n\nRequest:\n{req}")]

#fake section drafts that use every block type and every visual kind, with one wrong worked result and one bad edge


#a multiple choice check whose first option is right, each wrong option with its feedback
def mcqBlock(prompt, right, wrong, conceptHint=""):
    options = [right]
    feedback = ["Right."]
    for text, why in wrong:
        options.append(text)
        feedback.append(why)
    extra = ""
    if conceptHint:
        extra = " " + conceptHint
    return {"type": "check", "check_type": "mcq", "prompt": prompt, "options": options, "correct": 0,
            "option_feedback": feedback, "why_right": f"Yes: {right[0].lower() + right[1:]}.{extra}",
            "hint": "Go back to the plain-words definition in the step above.", "bloom": "understand",
            "difficulty": "easy"}


#the first section, plain words, an equation and a worked example
def sectionOne(key, name):
    return {
        "steps": [
            {"title": f"Step 1: what {name.lower()} means", "level": "simple", "concept": key,
             "key_ideas": [name.lower(), "plain words", "small example"],
             "picture": "an input going into a rule that produces an output number",
             "blocks": [
                 {"type": "md", "text": f"**{name}** in plain words: a rule that turns what you know into a "
                                        f"number you can compare [p. 1]. We build it up from one small example."},
                 {"type": "visual", "visual": {"kind": "cards", "title": "Three words to know", "cards": [
                     {"title": "Input", "text": "What you start from."},
                     {"title": "Rule", "text": "What you do to it."},
                     {"title": "Output", "text": "The number you compare."}]}},
                 {"type": "note", "text": "This example is beyond your materials: it only fixes the words."},
                 mcqBlock(f"Which description of {name.lower()} is right?", "A rule that produces a number to compare",
                      [("A list of facts to memorise", "Rote recall: the idea is a rule you apply, not a list."),
                       ("A picture with no numbers", "The picture helps, but the idea always ends in a number."),
                       ("Something only experts use", "It is used from the first example onwards.")]),
             ]},
            {"title": "Step 2: the rule as an equation", "level": "building", "concept": key,
             "key_ideas": ["weight times input", "plus offset", "y"],
             "blocks": [
                 {"type": "equation", "tex": "y = w x + b",
                  "say": "y equals w times x, plus b.",
                  "terms": [{"term": "$w$", "meaning": "the weight"}, {"term": "$b$", "meaning": "the offset"}]},
                 {"type": "worked", "text": "With $w = 2$, $x = 3$, $b = 1$: $y = 2 \\times 3 + 1 = \\mathbf{7}$",
                  "say": "2 times 3 plus 1 is 7.", "expr": "2*3 + 1", "result": "7"},
                 {"type": "check", "check_type": "numeric", "prompt": "With $w = 2$, $x = 4$ and $b = 1$, what is "
                                                                     "$y$?", "answer": "9", "expr": "2*4 + 1",
                  "why_right": "$2 \\times 4 + 1 = 9$.", "hint": "Multiply first, then add $b$.", "bloom": "apply"},
             ]},
        ],
        "panel": {"kind": "cycle", "title": "The loop this unit keeps coming back to",
                  "nodes": [{"id": "in", "label": "Input", "icon": "data"},
                            {"id": "rule", "label": "Rule", "icon": "gear"},
                            {"id": "out", "label": "Output", "icon": "model"}],
                  "edges": [{"source": "in", "target": "rule", "label": "apply"},
                            {"source": "rule", "target": "out", "label": "compute"},
                            {"source": "out", "target": "in", "label": "compare"}],
                  "cards": [{"title": "Input", "text": "What you know."}]},
    }


#the second section, a discounted sum with a deliberately wrong result and a plot
def sectionTwo(key, name):
    return {
        "steps": [
            {"title": "Step 3: a discounted sum, by hand", "level": "building", "concept": key,
             "key_ideas": ["later terms count less", "multiply by gamma each step", "sum stays finite"],
             "picture": "rewards over time steps, each later one discounted by gamma, adding up to the return",
             "blocks": [
                 {"type": "md", "text": "Each later term is multiplied by $\\gamma$ once more [p. 2]."},
                 {"type": "table", "columns": ["Step $k$", "Weight $\\gamma^k$ for $\\gamma = 0.9$"],
                  "rows": [["0", "1"], ["1", "0.9"], ["2", "0.81"]]},
                 #deliberately wrong result, the verifier recomputes expr and corrects it to 2.71
                 {"type": "worked", "text": "Terms $1, 1, 1$ with $\\gamma = 0.9$: $G = 1 + 0.9 + 0.81 = "
                                            "\\mathbf{2.81}$", "say": "1 plus 0.9 plus 0.81 is 2.81.",
                  "expr": "1 + 0.9 + 0.81", "result": "2.81"},
                 {"type": "check", "check_type": "short", "prompt": "Why does the discounted sum stay finite when "
                                                                    "it never ends?",
                  "answer": "Because each term is multiplied by a factor below one, the terms shrink geometrically "
                            "and the sum is bounded.", "rubric": ["mentions factor below one", "terms shrink"],
                  "why_right": "A geometric series with ratio below one converges.", "hint": "Think about the "
                                                                                           "size of later terms."},
             ]},
            {"title": "Step 4: what happens as gamma changes", "level": "harder", "concept": key,
             "key_ideas": ["gamma near 1 looks far ahead", "gamma near 0 is short-sighted"],
             "blocks": [
                 {"type": "md", "text": "Move the slider: with $\\gamma$ near 1 distant terms still count."},
                 {"type": "warn", "text": "A common mistake: using $\\gamma > 1$, which makes the sum grow forever."},
                 {"type": "goal", "title": "Goal link: explain your choice of gamma",
                  "text": "Say which value you chose and what changes when you vary it."},
                 mcqBlock("What does a small $\\gamma$ do?", "Makes later terms count very little",
                      [("Makes later terms count more", "That is $\\gamma$ above 1, which is not allowed."),
                       ("Has no effect on the sum", "Every term after the first is scaled by it."),
                       ("Makes every term equal", "That is $\\gamma = 1$ exactly.")]),
             ]},
        ],
        "panel": {"kind": "plot", "title": "How much is a term worth k steps later?", "x_label": "steps later, k",
                  "x_min": 0, "x_max": 20, "y_label": "weight", "y_min": 0, "y_max": 1,
                  "series": [{"label": "gamma^k", "expr": "g^x"}],
                  "params": [{"name": "g", "label": "discount gamma", "min": 0, "max": 1, "step": 0.01,
                              "value": 0.9}],
                  "readout": "A term 10 steps later counts {g^10} of its value."},
    }


#the third section, the sum as a loop with a staged code panel
def sectionThree(key, name, lang):
    code = ("total = 0\nweight = 1\nfor r in rewards:\n    total = total + weight * r\n    weight = weight * gamma"
            if lang != "matlab" else
            "total = 0;\nweight = 1;\nfor r = rewards\n    total = total + weight * r;\n    weight = weight * gamma;")
    return {
        "steps": [
            {"title": "Step 5: the sum as a loop", "level": "building", "concept": key,
             "key_ideas": ["running total", "weight shrinks each step"],
             "blocks": [
                 {"type": "md", "text": "The panel walks through the loop one stage at a time."},
                 {"type": "code", "lang": lang, "title": "loop", "code": code, "highlight": [4],
                  "notes": [{"lines": [1, 2], "text": "Start with nothing added and full weight."},
                            {"lines": [4], "text": "Add this term, scaled by its weight."},
                            {"lines": [5], "text": "Shrink the weight for the next term."}]},
                 {"type": "visual", "visual": {"kind": "sequence", "title": "The terms in order", "items": [
                     {"text": "$r_0$", "group": "term"}, {"text": "$\\gamma r_1$", "group": "scaled"},
                     {"text": "$\\gamma^2 r_2$", "group": "scaled"}]}},
                 mcqBlock("Which line makes later terms count less?", "Line 5",
                      [("Line 1", "Line 1 only starts the total at zero."),
                       ("Line 4", "Line 4 adds the term; the weight was already set."),
                       ("Line 2", "Line 2 sets the first weight to 1.")]),
             ]},
            {"title": "Step 6: predict, then check", "level": "harder", "concept": key,
             "key_ideas": ["weights", "total"],
             "blocks": [
                 {"type": "visual", "visual": {"kind": "bars", "title": "Weighted terms for $\\gamma = 0.5$",
                                               "bars": [{"label": "r0", "value": 2}, {"label": "r1", "value": 0},
                                                        {"label": "r2", "value": 1}]}},
                 {"type": "check", "check_type": "numeric", "prompt": "Terms $2, 0, 4$ with $\\gamma = 0.5$: what "
                                                                     "is the total?", "answer": "3",
                  "expr": "2 + 0.5*0 + 0.25*4", "why_right": "$2 + 0 + 0.25 \\times 4 = 3$.", "bloom": "apply"},
             ]},
        ],
        "panel": {"kind": "code", "title": "The loop, stage by stage", "lang": lang, "file": "loop", "code": code,
                  "stages": [
                      {"lines": [1, 2], "title": "Stage 1: start", "text": "Nothing added yet; full weight.",
                       "visual": {"kind": "bars", "title": "Before the loop", "bars": [{"label": "total", "value": 0},
                                                                                     {"label": "weight", "value": 1}]}},
                      {"lines": [3, 4], "title": "Stage 2: add a term", "text": "Each term is scaled and added.",
                       "visual": {"kind": "grid", "title": "Terms seen so far", "cells": [
                           [{"text": "r0", "tone": "good"}, {"text": "r1", "tone": ""}],
                           [{"text": "1", "tone": ""}]]}},
                      {"lines": [5, 99], "title": "Stage 3: shrink the weight", "text": "Multiply by gamma.",
                       "visual": {"kind": "table", "title": "Weight after each pass", "columns": ["pass", "weight"],
                                  "rows": [["1", "1"], ["2", "$\\gamma$"], ["3"]]}},
                  ]},
    }


#the code section, the function and a write it yourself exercise
def codeSection(key, name, lang):
    if lang == "python":
        ex = {"type": "exercise", "title": "Write it yourself: the discounted sum", "lang": "python",
              "prompt": "Complete `discounted_sum(rewards, gamma)` so it returns "
                        "$r_0 + \\gamma r_1 + \\gamma^2 r_2 + \\dots$",
              "starter": "def discounted_sum(rewards, gamma):\n    # TODO: add each reward times gamma to the power "
                         "of its position\n    pass\n",
              "solution": "def discounted_sum(rewards, gamma):\n    total = 0.0\n    for k, r in enumerate(rewards):"
                          "\n        total += (gamma ** k) * r\n    return total\n",
              "tests": ["assert discounted_sum([], 0.9) == 0",
                        "assert abs(discounted_sum([1, 1, 1], 0.9) - 2.71) < 1e-9",
                        "assert discounted_sum([2, 0, 4], 0.5) == 3"],
              "test_names": ["returns 0 for an empty list", "matches the worked example",
                             "discounts later rewards"],
              "hint": "Use enumerate to get each reward's position k, then add gamma ** k * r.",
              "text": "Loop over the rewards with their positions and add each one scaled by gamma to that power.",
              "rubric": ["loops over every reward", "scales by gamma to the power of the position"]}
        code = "def discounted_sum(rewards, gamma):\n    total, weight = 0.0, 1.0\n    for r in rewards:\n" \
               "        total += weight * r\n        weight *= gamma\n    return total"
    else:
        ex = {"type": "exercise", "title": "Write it yourself: the discounted sum", "lang": lang,
              "prompt": "Complete `discounted_sum(rewards, gamma)` so it returns the discounted total.",
              "starter": "function total = discounted_sum(rewards, gamma)\n  % TODO: add each reward times gamma^k\n"
                         "end\n",
              "solution": "function total = discounted_sum(rewards, gamma)\n  total = 0;\n  for k = 1:numel(rewards)\n"
                          "    total = total + gamma^(k-1) * rewards(k);\n  end\nend\n",
              "hint": "MATLAB indexes from 1, so the first reward has power 0: use k-1.",
              "rubric": ["loops over every reward", "uses power k-1"]}
        code = ("function total = discounted_sum(rewards, gamma)\n  total = 0; weight = 1;\n  for r = rewards\n"
                "    total = total + weight * r;\n    weight = weight * gamma;\n  end\nend")
    return {
        "steps": [
            {"title": "Step 7: the whole function", "level": "building", "concept": key,
             "key_ideas": ["loop with positions", "power of gamma", "return the total"],
             "blocks": [
                 {"type": "md", "text": "What the code does: add each reward scaled by $\\gamma^k$."},
                 {"type": "code", "lang": lang, "title": "discounted_sum", "code": code, "highlight": [4],
                  "notes": [{"lines": [3], "match": "for r in rewards", "text": "Visit each reward in turn."},
                            {"lines": [4], "match": "total += weight * r", "text": "Add it, scaled by its weight."},
                            {"lines": [5], "text": "Shrink the weight for the next reward."}]},
                 {"type": "visual", "visual": {"kind": "flow", "title": "What the function does", "nodes": [
                     {"id": "start", "label": "rewards, gamma", "tone": "start"},
                     {"id": "loop", "label": "for each reward"},
                     {"id": "done", "label": "total", "tone": "goal"}],
                     "edges": [{"source": "start", "target": "loop"}, {"source": "loop", "target": "done"},
                               {"source": "loop", "target": "nowhere", "label": "bad edge"}]}},
                 {"type": "warn", "text": "A common mistake: starting the power at 1 instead of 0."},
                 ex,
             ]},
        ],
        "panel": {"kind": "process", "title": "The algorithm in three steps", "steps": [
            {"title": "Start", "text": "Total is 0."}, {"title": "Loop", "text": "Add each scaled reward."},
            {"title": "Return", "text": "Give back the total."}]},
    }

#the teaching and visual rules every section prompt carries
from ..modules.expr import exprFunctions

#how to teach, sent with every section draft
teachingRules = (
    "You write one part of a Study Hub lecture page: interactive, rigorous and friendly, for a capable "
    "student meeting this topic and its maths for the first time, often studying alone and listening with "
    "read-aloud.\n"
    "How to teach (follow every rule):\n"
    "- Build simple to hard: plain words first, then a small example with real numbers, then notation one "
    "symbol at a time, then the full equation, then how it is used. Tag each step simple, building or "
    "harder.\n"
    "- Headings and step titles state the point as a claim about THIS material (pattern: \"<what this step "
    "shows, as a short sentence>\"), never a bare topic and never wording copied from these instructions.\n"
    "- Every equation gets what it says in words, a `say` reading for read-aloud with every symbol spoken "
    "as words (pattern: \"<symbol> sub <index> equals ...\"), `terms` for each new symbol, and a worked "
    "example with real numbers.\n"
    "- Worked examples show every intermediate value. Put plain arithmetic that computes the final value "
    "in `expr` (numbers and + - * / ^ ( ) and sqrt, exp, log only) and the final value in `result`; the "
    "server recomputes it and corrects mistakes, so make `expr` exactly the calculation the text "
    "describes.\n"
    "- A check every 1-2 steps. MCQ: 3-4 options, exactly one correct; every wrong option comes from a "
    "named misconception and its option_feedback says why it is tempting and why it is wrong; why_right "
    "says why the right answer is right. Numeric checks: `answer` is a number and `expr` MUST hold the "
    "arithmetic that computes it. An MCQ whose options are numbers MUST also carry `expr` computing the "
    "correct value.\n"
    "- Worked first, then faded: after a fully worked example, a later step leaves the last step to the "
    "student (a check).\n"
    "- Code is explained line by line; common mistakes go in a `warn` block. For every code note and code "
    "stage, set `match` to the exact text of the first code line it refers to (copied character for "
    "character from the code); the server finds the lines from `match`, so line numbers are only a "
    "fallback. Do not repeat a code block's code in a visual.\n"
    "- Code must be correct and must do exactly what the text and warn blocks say (check the maths in the "
    "code against the equations). Python code must compile.\n"
    "- Code is multi-line with real line breaks: one statement per line, never several statements joined "
    "with ; on one line, and never \\n escapes instead of line breaks.\n"
    "- Exercises (python): use the Python standard library only (no numpy). `solution` must pass every "
    "test; `starter` is the solution with the key lines replaced by a TODO comment and `pass`. Each test "
    "is self-contained (it defines its own inputs), deterministic (no randomness unless it seeds it, e.g. "
    "random.seed(1), or checks a statistical bound over many calls), only calls the student's function, "
    "and compares with exact values and isinstance checks (e.g. `r = f([1, 2]); assert isinstance(r, int) "
    "and r == 3`).\n"
    "- Ground everything in the source passages supplied and cite them in the text as [p. N]. Anything not "
    "in the sources is marked \"beyond your materials\". Never claim the lecturer or the materials say "
    "something they do not.\n"
    "- UK English. Plain, short sentences. No emoji, no filler, no slogans, no em-dash asides.\n"
    "- Maths in LaTeX: $...$ inline in text and table cells; `tex` holds display LaTeX without dollar "
    "signs."
)

#how to fill a visual, the plot functions are the ones the browser evaluates
visualStart = (
    "Visuals are templates filled with data, never code to run. Kinds: cycle (2-6 nodes in a loop + "
    "edges), flow (a flowchart: nodes + edges by node id), cards (3-6 title/text cards), table (columns + "
    "rows), sequence (items with a group used for colour), plot (x range, series with expr in x and param "
    "names, params as sliders with min/max/step/value, readout with {expression} parts; log is the natural "
    "log), bars (label/value), grid (rows of cells with optional tone good/bad/start/goal), process "
    "(numbered steps), code (lang + code + 2-6 stages; each stage highlights some line numbers, explains "
    "them and may show a small bars/grid/sequence/cards/table visual). Plot expressions use only x, the "
    "param names, numbers, + - * / ^ ( ) and the functions "
)
visualEnd = (
    ". Every edge must connect existing node ids. Pick the kind that shows the idea best and make it open "
    "mid-use (pre-filled, already showing a result). Animated scenes: for the one step per section where a "
    "designed, narrated picture helps most (a story, a mechanism, a worked number, a comparison), set the "
    "step's `picture` to one sentence saying what it should show; it is drawn separately."
)
visualRules = visualStart + ", ".join(exprFunctions) + visualEnd

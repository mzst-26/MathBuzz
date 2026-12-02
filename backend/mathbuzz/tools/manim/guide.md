# Manim guide

## Overview
Manim renders short maths animations (MP4, 10 to 30 seconds). Use it when MOTION teaches the idea: a secant
turning into a tangent, rectangles filling an area, a grid bending under a matrix, bars being sorted. For a still
picture use Graphviz or SymPy plots instead; they are much faster. You never write Manim or Python code: choose
one of the 12 scenes and fill its JSON params. A preview renders at 480p in the background (about 5 to 30 seconds);
the page shows the video when it is ready. Text in params is short plain text (no quotes, backslashes, braces,
angle brackets, #, $ or |). Formulas use LaTeX only in `equationSteps`, from an allow-list of maths macros.

## Action animate
Render one scene. Pick the scene whose "Use" matches the request, fill only its params, and keep numbers small
and friendly (integers or one decimal) so the student can follow. Functions are chosen by name from:
`x^2`, `x^3`, `sin`, `cos`, `exp`, `ln`, `abs`, `sqrt`. Where a template has `polynomial`, you may instead give
coefficients from the constant term up: `[1, -3, 2]` means 1 - 3x + 2x^2 (at most 5 numbers); leave it `[]` to
use `function`.

## Template functionTransform
Morphs y = f(x) into y = a f(b(x - h)) + k. Params: function, a, b, h, k (each -5 to 5), xRange [low, high].
Good: `{"function": "x^2", "a": 2, "b": 1, "h": 1, "k": -3}` (stretch by 2, right 1, down 3). Bad: changing
several things at once when teaching one idea; change one parameter per animation.

## Template derivativeTangent
A secant through x0 and x0 + h slides into the tangent as h goes to 0, with the slope shown. Params: function or
polynomial, x0 (pick a point where the curve is defined), hStart (0.2 to 3), xRange. Good:
`{"function": "x^2", "x0": 1, "hStart": 2, "xRange": [-3, 4]}`. Bad: x0 = 0 with `ln` (ln is not defined there).

## Template riemannSum
Rectangles under a curve for each n in nList (1 to 5 values, each 1 to 100), then the exact area. Params:
function or polynomial, a, b (the limits), nList, method (`left`, `right`, `center`). Good:
`{"function": "x^2", "a": 0, "b": 2, "nList": [2, 4, 8, 32]}`. Bad: nList [100] only (the student never sees the
sum improve).

## Template vectorAddition
Draws u, then v from the tip of u, then u + v. Params: u [x, y], v [x, y] (each -6 to 6), uName, vName (short
names up to 12 characters). Good: `{"u": [3, 1], "v": [1, 2]}`. Bad: vectors whose sum leaves the grid (keep sums
within -7 to 7 across and -4 to 4 up).

## Template matrixTransform
The grid with i hat (green) and j hat (red) moves under a 2x2 matrix; yellow lines are real eigenvector
directions, which stay on their own line. Params: matrix [[a, b], [c, d]] (each -4 to 4), showEigen. Good: shear
`[[1, 1], [0, 1]]`, rotation by 90 degrees `[[0, -1], [1, 0]]`, stretch `[[2, 0], [0, 0.5]]`.

## Template sortingAlgorithm
Bars swap as the algorithm runs. Params: algorithm (`bubble`, `insertion`, `selection`), values (4 to 12
integers from 1 to 99). Good: `{"algorithm": "bubble", "values": [5, 2, 9, 1, 6, 3]}`. Bad: 12 values for bubble
sort in a first lesson (too many swaps to follow; use 5 or 6).

## Template gradientDescent
A point steps downhill on a loss curve: x becomes x - learningRate * slope. Params: curve (`bowl`, `wavy` with
local minima, `steep`, `flat`), start (-4 to 4), learningRate (0.001 to 1.5), steps (3 to 40). Show a good rate
(bowl, 0.2) and a too-large rate (steep with 0.6 overshoots back and forth) in two separate animations.

## Template probabilityTree
Two stages. Params: first (2 or 3 outcomes `{label, p}`), second (2 or 3 outcomes `{label, p}` where p is a
list with one conditional probability for EACH first outcome, in the same order), highlight [first index,
second index] counting from 0. Probabilities of each stage must add up to 1. Good:
`{"first": [{"label": "Rain", "p": 0.3}, {"label": "Dry", "p": 0.7}], "second": [{"label": "Late", "p": [0.4, 0.1]},
{"label": "On time", "p": [0.6, 0.9]}], "highlight": [0, 0]}` means P(Late given Rain) = 0.4.

## Template unitCircle
A radius turns from angleStart to angleEnd (degrees, -720 to 720); sin is the red height and cos the blue width.
Params: angleStart, angleEnd, show (`sin`, `cos`, `both`). Good: `{"angleStart": 0, "angleEnd": 360}`.

## Template neuralForward
Inputs flow through layers; each unit lights up by its sigmoid activation. Params: layers (2 to 5 sizes, each 1
to 5; the first size is replaced by the number of inputs), inputs (1 to 5 numbers from -3 to 3), seed (weights
are random but repeatable). Blue links are positive weights, red negative. Good: `{"layers": [2, 3, 1],
"inputs": [1.0, -0.5]}`.

## Template equationSteps
Each line morphs into the next with an optional reason. Params: steps (2 to 8 of `{tex, plain, reason}`), pause
(seconds between steps). `tex` is LaTeX maths (allowed macros include \frac \sqrt \cdot \times \pm \le \ge \pi
\theta \sum \int \left \right \text; no $, %, #, \input or \def). `plain` is the same line in plain text, used when
LaTeX is not installed. Good: `{"tex": "\\frac{x}{2} = 4", "plain": "x/2 = 4", "reason": "divide by 2"}`.
Bad: a tex with `$...$` around it, or a reason longer than 60 characters.

## Template projectileMotion
A ball launched at a speed (1 to 50 m/s) and angle (5 to 85 degrees) on earth, moon or mars; range, maximum height
and time are written at the end. No air resistance. Good: `{"speed": 15, "angle": 45, "gravity": "earth"}`.

## Mistakes
1. Writing Python, Manim or LaTeX outside `equationSteps.tex`: only JSON values are allowed.
2. Choosing an animation for something static: use Graphviz, SymPy plot or a Blender still instead.
3. Too much at once: one idea per animation, 10 to 30 seconds.
4. Probabilities that do not add up to 1, or a second-stage list with the wrong number of entries.
5. Functions outside their domain (`ln` or `sqrt` with x0 at or below 0).
6. Expecting exact formulas on axes without LaTeX: numbers are hidden then; say the values in your text.

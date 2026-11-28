# SymPy guide

## Overview
SymPy does exact maths. Use it to CHECK maths (never trust mental arithmetic for a student's step), to show
worked steps, and to draw function graphs. You never write Python. You pick a template and fill JSON params.
Maths goes in as text, at most 300 characters, in plain calculator style or simple LaTeX:
- Good: `x^2 + 2x + 1`, `2 sin(x) cos(x)`, `\frac{1}{x+1}`, `sqrt(x)`, `e^(2x)`, `ln(x)`, `pi/2`, `3x - 4 = 11`.
- Bad: `y = x²` (use `^2`), `sin²x` (write `sin(x)^2`), `2 × 3` (write `2*3`), words such as `the square of x`,
  `\begin{cases}`, Python code, or several equations in one field.
Single letters are variables. A longer variable name (such as `mass`) must be listed in `variables`. Allowed
functions: sin cos tan sec csc cot asin acos atan sinh cosh tanh exp log ln sqrt abs factorial; constants pi, e, oo
(infinity). `log` is the natural logarithm. One `=` at most makes an equation.
Results come back as LaTeX in a JSON result (and an SVG for plots). Show the result to the student in your words.

## Action check
Check a student's work. Use `checkEquivalent` when the student rewrote an expression or equation (a step), and
`checkSolution` when the student found answers to an equation. Never reveal a full worked solution while checking
unless the student asked for it.

## Action solve
Solve an equation for one unknown (`solveEquation`) or 2 to 4 equations together (`solveSystem`). Use it to make
answer keys or to show steps the student asked for.

## Action differentiate
Derivatives with the rule named at each step (`differentiate`), or the tangent line at a point with a plot
(`tangentLine`).

## Action integrate
Indefinite integrals with the method (`integrateSteps`) or a definite integral between limits
(`definiteIntegral`). Slower (medium cost), so it runs as a background job.

## Action plot
A clean SVG graph of one function (`plotFunction`) or 2 to 4 on the same axes (`plotCompare`). Choose a range
that shows the interesting part: roots, turning points, a few periods of a trig function.

## Action explore
Rewrite an expression (`simplifyForms`), find a limit (`limitSteps`), a Taylor polynomial (`seriesExpand`) or a
matrix result (`matrixOps`).

## Template checkEquivalent
Params: before, after (expressions or equations), variables (long variable names, usually []).
Good: `{"before": "(x+1)^2", "after": "x^2 + 2x + 1"}`; `{"before": "2x + 3 = 11", "after": "2x = 8"}`.
Bad: `{"before": "(x+1)^2 = x^2 + 2x + 1"}` (that is one field holding both sides of the step).
Result: equal true, false or null (could not decide), method, and a counterexample point when false.

## Template checkSolution
Params: equation, variable (default x), values (1 to 6 proposed answers as text, such as "2", "-1/3", "pi/4").
Result: for each value whether it satisfies the equation, plus any real solutions that are missing.
Good: `{"equation": "x^2 - 5x + 6 = 0", "values": ["2", "3"]}`. Bad: `{"values": ["x = 2"]}` (give the value only).

## Template solveEquation
Params: equation, variable, domain (`real` default, `complex`, `integer`). An expression without `=` is solved
as expression = 0. Result: steps (rearrange, degree, discriminant, factorisation) and solutions.
Good: `{"equation": "2x^2 - 8 = 0"}`. Bad: an inequality such as `x > 2` (not supported).

## Template solveSystem
Params: equations (2 to 4 texts), variables (the unknowns, 2 to 4). Good:
`{"equations": ["x + y = 10", "x - y = 2"], "variables": ["x", "y"]}`. Bad: one text with two equations.

## Template differentiate
Params: expression, variable, order (1 to 4). Steps explain the first derivative; the result is the derivative
of the chosen order. Good: `{"expression": "x^2 sin(x)"}`. Bad: `{"expression": "d/dx x^2"}` (give the function only).

## Template tangentLine
Params: expression, variable, at (the x value), xMin, xMax (plot range around the point).
Result: point, slope, line `y = ...` and a plot of the curve with its tangent.

## Template integrateSteps
Params: expression, variable. Result: rule steps (power rule, substitution, by parts...) and the antiderivative
with + C. Good: `{"expression": "x sin(x)"}`. Bad: including `dx` or the integral sign in the expression.

## Template definiteIntegral
Params: expression, variable, lower, upper (as text: "0", "pi", "oo" for infinity). Result: F(x), the F(b) - F(a)
step, the exact value and a decimal.

## Template plotFunction
Params: expression (right-hand side only: for y = x^2 give `x^2`), variable, xMin, xMax, title (short, optional).
Good: `{"expression": "sin(x)", "xMin": -6.3, "xMax": 6.3}`. Bad: `{"expression": "y = sin(x)"}`.

## Template plotCompare
Params: expressions (2 to 4), variable, xMin, xMax, title. Use for "which grows faster", a function and its
derivative, or before and after a transformation (`x^2` and `(x-2)^2 + 1`).

## Template simplifyForms
Params: expression, form (`simplify`, `expand`, `factor`, `partialFractions`, `cancel`, `trigSimplify`),
variables. Good: `{"expression": "x^2 - 9", "form": "factor"}`.

## Template limitSteps
Params: expression, variable, point (text, "oo" for infinity), direction (`both`, `+` from above, `-` from below).
Result: what direct substitution gives, a L'Hopital hint for 0/0, and the value.

## Template seriesExpand
Params: expression, variable, point (number), order (1 to 10). Result: the Taylor polynomial and a plot of the
function against it.

## Template matrixOps
Params: matrix (1 to 5 rows of 1 to 5 numbers, all rows the same length), operation (`determinant`, `inverse`,
`eigen`, `rref`, `transpose`, `rank`). Determinant, inverse and eigen need a square matrix.
Good: `{"matrix": [[2, 1], [1, 3]], "operation": "eigen"}`. Bad: `{"matrix": "[[2,1],[1,3]]"}` (a text, not a list).

## Mistakes
1. Unicode maths symbols (², ×, ÷, √): write `^2`, `*`, `/`, `sqrt()`.
2. A function power like `sin^2 x`: write `sin(x)^2`.
3. A multi-letter variable not listed in `variables`.
4. Putting both sides of a student step into one field of checkEquivalent.
5. Using `y =` in a plot: give only the right-hand side.
6. Asking SymPy for a proof in words: it returns maths; you explain it.
7. Treating `equal: null` as wrong: it means "could not decide"; say so and check another way.

# JSXGraph guide

## Overview
JSXGraph builds interactive maths in the student's browser: sliders, draggable points and live read outs. It is
bundled with the app (MIT licence) and replaces GeoGebra, whose apps are not free software. You never write
JavaScript or JessieCode. You pick one template and fill its params; formulas are parsed by the app's own safe
parser (no eval) and checked before anything is drawn.

Formulas (fields `function`, `functions`, `x`, `y`):
- Numbers, `+ - * / ^` (or `**`), brackets, `pi`, `e`, and the functions `sin cos tan exp log ln log10 log2 sqrt
  abs floor ceil round pow min max tanh sigmoid`. `log` and `ln` are both the natural log. Angles are in radians.
- The variable is `x` for graphs and `t` for parametric curves. Slider names (one letter, not `e` or `x`) may also
  be used in `sliderFunction`.
- Write multiplication: `2*x` is safest (`2x` also works). `-x^2` means `-(x^2)`.
- Good: `a*sin(b*x)`, `exp(-x^2/2)`, `1/(1+exp(-k*(x-m)))`. Bad: `y = x^2` (no `y =`), `sin x` (brackets needed),
  `x²`, `Math.sin(x)`, degrees.
- `window` sets what the student sees: `{xMin, xMax, yMin, yMax}` with min below max. Choose it so the interesting
  part fills the view: a parabola `x^2` near the vertex needs about -4 to 4, not -100 to 100.

## Action explore
Builds one interactive figure. Pick the template by the request:

| Request sounds like | Template |
|---|---|
| what does changing a or b do | sliderFunction |
| derivative, gradient at a point, tangent | tangentLine |
| sin and cos, the unit circle, radians | unitCircle |
| centroid, circumcentre, Euler line | triangleCentres |
| adding vectors, resultant, components | vectorAddition |
| area under a curve, integration as a sum | riemannSums |
| translate, stretch, reflect a graph | transformations |
| circle theorems | circleTheorem |
| parametric equations, a path in t | parametricCurve |
| normal distribution, z scores, probability | normalArea |

## Template sliderFunction
Use to explore parameters. `functions`: 1 to 3 formulas in x; `sliders`: 0 to 4 `{name, min, max, value, step}`;
the value must lie between min and max. Every name used in a formula must be a slider. Good: `m*x + c` with
sliders m and c. Bad: a slider named `x` or `e`, or a formula using a name that has no slider.

## Template tangentLine
Use for gradients. `function` in x and `x0`, where the draggable point starts. The tangent line and its gradient
(a numerical derivative) update as the point moves. Good: `x^3 - 3*x` to find the stationary points at x = -1 and 1.

## Template unitCircle
Use for trigonometry. `angleDegrees` 0 to 360 is the start angle; the student drags the point. `radians` also shows
the angle in radians, `showTan` draws the tangent length.

## Template triangleCentres
Use for triangle geometry. `corners`: exactly three `{x, y}` points (keep them within -6 to 6); `centres`: any of
`centroid` (medians meet), `circumcentre` (perpendicular bisectors, centre of the circumcircle), `incentre` (angle
bisectors, centre of the incircle), `orthocentre` (altitudes). `eulerLine` draws the line through centroid,
circumcentre and orthocentre. Good: an obtuse triangle to show the circumcentre outside it.

## Template vectorAddition
Use for vectors. `a` and `b` are the starting vectors as `{x, y}` (keep within -6 to 6). The sum is drawn tip to
tail; `showDifference` adds a - b, `showComponents` draws the x and y components of a and b.

## Template riemannSums
Use for integration. `function` in x, interval `a` to `b` (a below b), `n` rectangles to start (the student changes
it with a slider up to 100), `rule`: `left`, `right`, `middle` or `trapezoidal`. The sum and the exact area
(numerical) are shown. Good: `x^2` on 0 to 2 (area 8/3). Bad: an interval where the function is undefined.

## Template transformations
Use for graph transformations. Give the base `function` f(x); the page draws f and y = a f(b (x - c)) + d with four
sliders. Good: `x^2`, `sin(x)`, `abs(x)`, `sqrt(x)`. The window should fit the base graph with room to move.

## Template circleTheorem
Use for circle theorems. `theorem`: `centre` (angle at the centre is twice the angle at the circumference),
`sameSegment` (angles in the same segment are equal) or `semicircle` (angle in a semicircle is 90 degrees). Points
on the circle are draggable and the angles are measured live.

## Template parametricCurve
Use for curves in t. `x` and `y` are formulas in t (no x), `tMin` below `tMax`. A point moves along the curve with a
t slider. Good: `cos(t)`, `sin(t)` on 0 to 6.283 for a circle; `10*t`, `10*t - 4.9*t^2` for a projectile.

## Template normalArea
Use for normal probabilities. `mean`, `sd` (positive), `lower` and `upper` bounds (lower below upper). The shaded
area and its probability update as the bounds are dragged. Good: mean 0, sd 1, bounds -1 and 1 (about 0.683).

## Mistakes
- Writing `y =` or `f(x) =` in a formula, or using degrees inside sin and cos.
- Using a letter in a formula that is not a slider (or using `x` in a parametric curve).
- Windows that are far too big, so the interesting part is a dot.
- Ranges the wrong way round (min above max, a above b, lower above upper).
- Asking for constructions this tool has no template for; describe them in words or use a static diagram.

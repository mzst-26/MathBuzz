# R guide

## Overview
R is a statistics language. You never write R: choose a template and give numbers. The script runs in a closed sandbox. Use small made up or textbook numbers to teach a method; for coursework data do not run the student's assessed analysis for them, show the method on parallel numbers. Always explain a p value in words: it is the chance of a result at least this extreme if nothing is going on, not the chance the hypothesis is true.

## Action stats
Runs one script on numbers you give. Result: a JSON of statistics and `plot.png`. Quote the numbers from the result, do not compute them yourself.

## Template tTest
Params: `x` (2 to 200 numbers), `y` (leave `[]` for a one sample test against `mu`), `paired`, `alternative`, `alpha`. Good: two groups of 6 measurements.

## Template linearModel
Params: `x` and `y`, same length, at least 3. Result: `intercept`, `slope`, `rSquared`, `residualSd`, `slopePValue`.

## Template anovaOneWay
Params: `groups` 2 to 6 of `{name, values}` (2 or more values each, different names), `alpha`. Result: `fValue`, `pValue`, `groupMeans`.

## Template distribution
Params: `distribution`, then `mean` and `sd` (normal), `n` and `prob` (binomial) or `lambda` (Poisson), and `q`. Result: `probabilityAtOrBelow` and `probabilityAbove`. Good: IQ `{"distribution": "normal", "mean": 100, "sd": 15, "q": 115}`.

## Mistakes
1. Using assessed coursework data: use parallel numbers.
2. Mixing up paired and two sample tests: paired needs the same people measured twice, x and y of equal length.
3. Fewer than 2 values per group.
4. Saying a p value is the probability the null is true.

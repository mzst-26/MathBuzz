# Jupyter guide

## Overview
A notebook is a document of code cells with their results. You never write code: choose a template and fill its numbers. It runs on the computer inside a closed sandbox with no network and no access to the student's files. Use it to SHOW an idea with data (a histogram, a fit, a simulation), always on made up data with a `seed`. The numbers are real results, not guesses: quote them from the output. Never put assessed coursework data in params.

## Action run
Runs one template. Output: `notebook.ipynb` (executed, to open in Jupyter), `figure1.png`... and `result.json` with the printed text of each cell. Each cell may run 30 seconds. Numbers come from a seeded random generator, so the same params give the same output.

## Template dataExploration
Params: `n` 10 to 5000, `mean`, `sd` 0.1 to 50, `bins` 5 to 60, `seed`. Good: n 200, mean 10, sd 2.

## Template plotFunction
Params: `function` from the list, `xMin` below `xMax` (refused otherwise).

## Template regressionExample
Params: `n`, `noise` 0 to 2, `degree` 1 to 8, `seed`. The data come from 1 + 2x - 1.5x^2. Degree 1 underfits; degree 8 with n 8 overfits. Run two degrees to compare.

## Template probabilitySim
Params: `experiment` (`coin` share of heads, `dice` share of sixes, `twoDice` share of sevens), `trials` 10 to 200000, `seed`.

## Mistakes
1. Using real or assessed data: templates generate their own data.
2. Changing many numbers at once: change one thing so the student sees its effect.
3. A very large `n` or `trials`: the limits are in each template.
4. Expecting extra packages such as pandas or scikit-learn: only numpy and matplotlib are guaranteed.

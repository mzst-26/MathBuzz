# GNU Octave guide

## Overview
GNU Octave runs MATLAB-style code. It has two uses here. First, RUN the student's own code (action run) inside a
closed OS sandbox with no network and no access to their files, and report the printed output and figures.
Second, show machine learning and maths DEMOS (actions demo and plot) on small synthetic datasets: every
algorithm is written out by hand in the template, so the student can read how it works.
Academic integrity: demos always use synthetic, parallel data. Never put a student's assessed data, assessed
questions or a model answer into params, and never write the code a student must submit. To help with
coursework, run the student's own code, explain errors, and show the method on a parallel demo.
Octave and MATLAB differ in places, see Mistakes. Runs take 1 to 5 seconds and are queued as background jobs.

## Action run
Runs code the STUDENT wrote (or pasted) and returns what it printed plus every figure as PNG. Use it for "run
this", "why does my code fail", "what does this print". If it stops with an error, the error line comes back;
explain it in plain words and point to the line. Do not rewrite their whole program; suggest the smallest fix.

## Action demo
Machine learning demos on synthetic 2D data: `gaussianData2d`, `naiveBayesDemo`, `kmeansDemo`, `gmmDemo`,
`pcaDemo`, `knnBoundary`, `linearRegression`, `confusionMetrics`. Datasets: `twoBlobs`, `threeBlobs`, `elongated`
(two stretched, correlated classes, good for showing why full covariances matter), `moons` (two curved classes, good
for k-NN). n is points per class; seed makes it repeatable.

## Action plot
Maths plots: `functionPlot`, `odeSolve`, `signalFft`.

## Template studentCode
Params: code (the student's code as text, up to 20,000 characters). Calls that reach outside the sandbox are
refused with a clear message: system, unix, dos, popen, web and url functions, pkg, java, python, mex,
loadlibrary, setenv and shell escapes with `!`. Good: the student's script exactly as they wrote it. Bad: code
you wrote yourself as an answer to their assessment; a script that loads files the sandbox cannot see (their
data files are not available: tell them to paste a small sample or generate data with gaussianData2d).

## Template gaussianData2d
Samples n points per class from 2D Gaussians and saves `data.csv` (x1, x2, class) plus a scatter plot.
Params: means (2 to 4 rows of [x, y]), covs (one per mean, written as [a, b, b, d] for the matrix [[a, b], [b, d]],
which must be symmetric with a > 0 and ad - b^2 > 0), n, seed. Good:
`{"means": [[0, 0], [3, 3]], "covs": [[1, 0.3, 0.3, 1], [1, -0.2, -0.2, 0.8]]}`. Bad: `[1, 2, 2, 1]`
(ad - b^2 < 0, not a valid covariance).

## Template naiveBayesDemo
Gaussian naive Bayes by hand (per-class means and standard deviations, log priors) with decision regions, a
confusion matrix and accuracy. Params: dataset, n, prior (`empirical` from class sizes, `uniform`), seed.
Use `elongated` to show where the independence assumption hurts.

## Template kmeansDemo
k-means by hand (assign each point to the nearest centroid, move centroids to the mean) with an elbow plot of
the within-cluster sum of squares for k = 1 to maxK. Params: dataset, n, k, maxK (at least k), iterations, seed.

## Template gmmDemo
A Gaussian mixture fitted by expectation maximisation by hand, with density contours and the log likelihood per
iteration. Params: dataset, n, k, covType (`full`, `diagonal`), regularisation (small number added to the
covariance diagonal, 0.001 is safe), iterations, seed.

## Template pcaDemo
PCA from the eigenvectors of the covariance of correlated 3D data: scree plot and projection. Params: n,
components (1 or 2), seed.

## Template knnBoundary
k-NN decision regions by hand. Params: dataset, n, k (1 to 25), seed. Show k = 1 (jagged, overfits) and k = 15
(smooth) as two runs.

## Template linearRegression
Polynomial least squares on noisy data from y = 0.5x^2 - x + 1, with residuals and the mean squared error.
Params: n, degree (1 to 6), noise, seed. Degree 1 underfits, 2 fits, 6 with little data overfits.

## Template confusionMetrics
Precision, recall, F1 per class and accuracy. Params: matrix (square, rows are the true class, columns the
predicted class, counts). Good: `{"matrix": [[50, 5], [10, 35]]}`.

## Template functionPlot
Params: function (`sin`, `cos`, `exp`, `log`, `sigmoid`, `gaussian`, `relu`, `tanh`, `square`), xMin, xMax.

## Template odeSolve
Solves a model with ode45 and plots it over time. Params: model (`decay` dy/dt = -r y, `logistic` growth to 10,
`oscillator` y'' = -r^2 y, `sir` epidemic with infection rate r and recovery 0.1), rate, tEnd.

## Template signalFft
A sum of sines plus noise and its amplitude spectrum. Params: components (1 to 4 rows of [frequency in Hz,
amplitude]), noise, sampleRate (keep it more than twice the highest frequency, or aliasing appears).

## Mistakes
1. Writing the student's assessed solution, or putting assessed data or questions into params.
2. MATLAB-only syntax fails in Octave: string arrays with double quotes and `+` ("a" + "b"), `arguments` blocks,
   some name-value options of fitcnb, fitgmdist and plot helpers (gscatter options, confusionchart,
   plotconfusion). Say "this part is MATLAB-only" and suggest the Octave form.
3. Random numbers differ between Octave and MATLAB even with the same seed: compare shapes and accuracies, never
   exact numbers.
4. Statistics functions (fitcnb, fitgmdist, kmeans, fitcknn) need `pkg install -forge statistics` once; the demos
   here do not.
5. Expecting the student's data files to exist in the sandbox: they do not.
6. Using Octave for symbolic maths: use SymPy.

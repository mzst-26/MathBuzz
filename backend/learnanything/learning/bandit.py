#picks a teaching strategy per student with thompson sampling, the reward is how well the next answer went
import random

strategies = {
    "intuition": "Start from an everyday intuition or picture, then build to the precise idea and notation.",
    "worked_example": "Lead with a fully worked concrete example with real numbers, then generalise; "
                      "finish with a similar example where the student does the last step.",
    "analogy": "Explain through a well-chosen analogy, state clearly where the analogy breaks, then the real idea.",
    "formal": "Give a precise definition first, then unpack each part with a small example and a non-example.",
}


#sample a success rate for every strategy from its beta prior and pick the best, stats is name to (alpha, beta)
def choose(stats, rng=None):
    if rng is None:
        rng = random
    best = "worked_example"
    bestValue = -1.0
    for name in strategies:
        alpha, beta = stats.get(name, (1.0, 1.0))
        value = rng.betavariate(max(alpha, 1e-3), max(beta, 1e-3))
        if value > bestValue:
            best = name
            bestValue = value
    return best


#the new (alpha, beta) of a strategy after a reward between 0 and 1
def reward(stats, strategy, value):
    alpha, beta = stats.get(strategy, (1.0, 1.0))
    value = min(1.0, max(0.0, value))
    return alpha + value, beta + (1.0 - value)

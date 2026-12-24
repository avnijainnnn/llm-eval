"""The statistics. Every function is short enough to explain on a whiteboard.

Random numbers use a fixed seed, so the same data always gives the same answer.
"""
from itertools import product
from math import sqrt

import numpy as np

SEED = 0
Z95 = 1.959964  # 97.5th percentile of the normal distribution


def wilson_interval(successes, n):
    """95% interval for a proportion. Stays sensible at 0%, 100% and small n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p, z2 = successes / n, Z95**2
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z95 * sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_interval(values, reps=10_000):
    """95% percentile bootstrap interval for a mean.

    Resample the questions with replacement many times, take the mean each
    time, and keep the middle 95% of those means.
    """
    x = np.asarray(values, float)
    if len(x) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(SEED)
    means = x[rng.integers(0, len(x), size=(reps, len(x)))].mean(axis=1)
    return tuple(float(v) for v in np.percentile(means, [2.5, 97.5]))


def mean_interval(values):
    """Wilson if every value is 0 or 1, bootstrap otherwise."""
    if all(v in (0, 1) for v in values):
        return wilson_interval(sum(values), len(values))
    return bootstrap_interval(values)


def sign_flip_p(diffs, alternative="two-sided", reps=20_000):
    """Paired randomisation test on per-question differences (new - old).

    If the two systems were equally good, each difference could just as well
    have had the opposite sign. So flip signs at random, and ask how often the
    mean comes out at least as extreme as the one observed.

    alternative="less" asks only "is the new system worse?".
    """
    d = np.asarray(diffs, float)
    d = d[d != 0]  # a zero stays zero whichever way it is flipped
    n = len(d)
    if n == 0:
        return 1.0
    exact = n <= 14
    if exact:  # few enough to try every combination of signs
        signs = np.array(list(product([1, -1], repeat=n)))
    else:
        signs = np.random.default_rng(SEED).choice([1, -1], size=(reps, n))
    flipped, observed = signs @ d, d.sum()
    eps = 1e-9  # so equal sums count as equal despite rounding
    if alternative == "less":
        extreme = flipped <= observed + eps
    else:
        extreme = np.abs(flipped) >= abs(observed) - eps
    # The +1s count the observed data as one of the random draws, so an
    # estimated p-value can never be exactly zero.
    return float(extreme.mean() if exact else (extreme.sum() + 1) / (reps + 1))


def holm(p_values):
    """Holm-adjusted p-values: controls the chance of any false alarm."""
    m = len(p_values)
    adjusted, running_max = [0.0] * m, 0.0
    for rank, i in enumerate(sorted(range(m), key=lambda i: p_values[i])):
        running_max = max(running_max, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running_max
    return adjusted


def detectable_difference(diffs):
    """Rough smallest true difference this many questions would usually catch
    (80% of the time, two-sided 5% test): (1.96 + 0.84) * standard error."""
    d = np.asarray(diffs, float)
    if len(d) < 2 or d.std(ddof=1) == 0:
        return float("nan")  # no variation seen, so nothing to estimate from
    return float(2.80 * d.std(ddof=1) / sqrt(len(d)))


def compare_paired(old, new):
    """Compare two systems on the same questions, in the same order."""
    diffs = [b - a for a, b in zip(old, new, strict=True)]
    low, high = bootstrap_interval(diffs)
    return {
        "n": len(diffs),
        "diff": float(np.mean(diffs)) if diffs else float("nan"),
        "low": low,
        "high": high,
        "p": sign_flip_p(diffs),
        "detectable": detectable_difference(diffs),
        "better": sum(d > 0 for d in diffs),
        "worse": sum(d < 0 for d in diffs),
    }


def cohens_kappa(human, rater):
    """Agreement beyond what two raters would reach by chance."""
    n = len(human)
    if n == 0:
        return float("nan")
    observed = sum(h == r for h, r in zip(human, rater, strict=True)) / n
    ph, pr = sum(human) / n, sum(rater) / n
    chance = ph * pr + (1 - ph) * (1 - pr)
    return float("nan") if chance == 1 else (observed - chance) / (1 - chance)


def corrected_rate(raw_rate, sensitivity, specificity):
    """Rogan-Gladen: the true rate, given a rater with known error rates."""
    informative = sensitivity + specificity - 1
    if not informative > 0:  # also catches NaN; such a rater is no better than chance
        return float("nan")
    return min(1.0, max(0.0, (raw_rate + specificity - 1) / informative))

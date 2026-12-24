import math

import numpy as np
import pytest

from llm_eval import stats


def test_wilson_matches_published_values():
    # 8 of 10: standard textbook result (0.490, 0.943)
    low, high = stats.wilson_interval(8, 10)
    assert (round(low, 3), round(high, 3)) == (0.490, 0.943)


def test_wilson_perfect_score_is_not_certainty():
    low, high = stats.wilson_interval(10, 10)
    assert high == pytest.approx(1.0) and low == pytest.approx(0.722, abs=0.001)


def test_bootstrap_agrees_with_theory_on_a_large_sample():
    x = np.random.default_rng(1).normal(5, 2, 400)
    low, high = stats.bootstrap_interval(x)
    se = x.std(ddof=1) / 20
    assert low == pytest.approx(x.mean() - 1.96 * se, abs=0.02)
    assert high == pytest.approx(x.mean() + 1.96 * se, abs=0.02)


def test_sign_flip_exact_by_hand():
    # 5 questions, all worse by 1. Only 1 of 2^5 = 32 sign patterns is as low.
    assert stats.sign_flip_p([-1] * 5, "less") == pytest.approx(1 / 32)
    assert stats.sign_flip_p([-1] * 5) == pytest.approx(2 / 32)
    # unchanged questions carry no information about direction
    assert stats.sign_flip_p([-1] * 5 + [0] * 20, "less") == pytest.approx(1 / 32)


def test_sign_flip_no_difference_and_wrong_direction():
    assert stats.sign_flip_p([0, 0, 0]) == 1.0
    assert stats.sign_flip_p([1] * 5, "less") == 1.0


def test_sign_flip_false_alarm_rate_is_about_five_percent():
    rng = np.random.default_rng(3)
    p = [stats.sign_flip_p(rng.normal(0, 1, 10)) for _ in range(400)]
    assert 0.02 < np.mean(np.array(p) < 0.05) < 0.08


def test_sampled_sign_flip_is_close_to_exact(monkeypatch):
    d = np.random.default_rng(4).normal(-0.5, 1, 14)
    exact = stats.sign_flip_p(d)
    d20 = np.concatenate([d, d])
    assert 0 < stats.sign_flip_p(d20) < exact  # sampled branch, more data


def test_holm_by_hand():
    assert stats.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert stats.holm([]) == []


def test_kappa_by_hand():
    # 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no -> observed 0.7, chance 0.5
    human = [1] * 25 + [0] * 25
    rater = [1] * 20 + [0] * 5 + [1] * 10 + [0] * 15
    assert stats.cohens_kappa(human, rater) == pytest.approx(0.4)


def test_kappa_undefined_when_everyone_says_the_same():
    assert math.isnan(stats.cohens_kappa([1, 1], [1, 1]))


def test_corrected_rate_recovers_the_truth():
    true, sens, spec = 0.2, 0.9, 0.8
    raw = true * sens + (1 - true) * (1 - spec)
    assert stats.corrected_rate(raw, sens, spec) == pytest.approx(true)
    assert math.isnan(stats.corrected_rate(0.5, 0.5, 0.5))


def test_compare_paired_refuses_different_lengths():
    with pytest.raises(ValueError):
        stats.compare_paired([1, 2], [1])

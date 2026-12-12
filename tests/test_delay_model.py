"""The synthetic delay model is skewed like real bus delays, not uniform/normal."""

import random
import statistics

from backend.app.routers.late import MAX_EARLY_SECONDS, MAX_LATE_SECONDS
from scripts.delay_model import EARLY_PROB, MAX_EARLY_S, MAX_LATE_S, route_mean_late, sample_delay


def test_shape_of_the_distribution():
    rng = random.Random(42)
    xs = [sample_delay(rng, 150) for _ in range(50_000)]
    early = [x for x in xs if x < 0]
    late = [x for x in xs if x >= 0]

    assert abs(len(early) / len(xs) - EARLY_PROB) < 0.01
    # Exponential (truncated at 20 min): mean ~ 150 s, and the median well below the mean (right skew).
    assert 135 < statistics.mean(late) < 160
    assert statistics.median(late) < 0.8 * statistics.mean(late)
    # A long tail exists, but it is capped.
    assert max(xs) <= MAX_LATE_S and sum(x > 600 for x in xs) > 0
    # Redrawn, not clamped: no pile-up exactly at the limit.
    assert sum(x == MAX_LATE_S for x in xs) < 5
    assert min(xs) >= -MAX_EARLY_S


def test_generated_values_are_always_accepted_by_the_api():
    assert MAX_EARLY_S <= MAX_EARLY_SECONDS
    assert MAX_LATE_S <= MAX_LATE_SECONDS


def test_routes_differ():
    rng = random.Random(1)
    means = [route_mean_late(rng, 150) for _ in range(1000)]
    assert 75 <= min(means) and max(means) <= 300

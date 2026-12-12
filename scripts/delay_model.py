"""A simple, realistic model of bus delays for synthetic data.

Observed city-bus delays are not uniform or normal: most arrivals are a
little late, a few are early, and a long tail is very late (traffic jams).
We model that as an asymmetric exponential (Laplace-like) mixture:

    with probability EARLY_PROB:  delay = -Exp(mean MEAN_EARLY_S),  at most 5 min early
    otherwise:                    delay = +Exp(mean_late),           at most 20 min late

mean_late varies per route (route_mean_late), because some lines run in
heavier traffic than others. The bounds stay inside the API's accepted
window (15 min early, 20 min late). Values over a bound are redrawn, not
clamped, so there is no artificial spike at the limit.
"""

import random

EARLY_PROB = 0.15
MEAN_EARLY_S = 60.0
MAX_EARLY_S = 5 * 60
MAX_LATE_S = 20 * 60
BASE_MEAN_LATE_S = 150.0


def route_mean_late(rng: random.Random, base: float = BASE_MEAN_LATE_S) -> float:
    """Per-route mean lateness: between half and double the base."""
    return base * rng.uniform(0.5, 2.0)


def sample_delay(rng: random.Random, mean_late: float = BASE_MEAN_LATE_S) -> int:
    """One delay in seconds; negative means the bus arrived early."""
    if rng.random() < EARLY_PROB:
        return -_truncated_exp(rng, MEAN_EARLY_S, MAX_EARLY_S)
    return _truncated_exp(rng, mean_late, MAX_LATE_S)


def _truncated_exp(rng: random.Random, mean: float, limit: int) -> int:
    while True:
        x = int(rng.expovariate(1 / mean))
        if x <= limit:
            return x

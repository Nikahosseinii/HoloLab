"""A synthetic communication model, designed to run on a laptop without a GPU."""

import random

OUTAGE_THRESHOLD = 0.05
COST_KB = {"reuse": 0, "view": 24, "refresh": 64}
DATA_WEIGHT = 0.55
NOTE = (
    "Synthetic simulation with a soft per-step budget. Outage means error > 0.05. "
    "The adaptive rule is a teaching heuristic, not measured data or a reproduction "
    "of active inference research."
)


def _motion(rng):
    """Occasional large changes interrupt a stream of small camera movements."""
    if rng.random() < 0.18:
        return rng.uniform(0.08, 0.22)
    return rng.uniform(0.003, 0.026)


def _score(error, size, budget):
    """Penalize error, data usage and any amount above the soft budget."""
    excess = max(0, size - budget)
    return error / OUTAGE_THRESHOLD + DATA_WEIGHT * size / budget + excess / budget


def _run(trace, budget, adaptive):
    actions = {name: 0 for name in COST_KB}
    errors = []
    error = 0.0
    for motion in trace:
        drift = min(1.0, error + motion)
        # An idealized view update removes 65% of drift. A refresh clears it.
        residual = {"reuse": drift, "view": 0.35 * drift, "refresh": 0.0}
        action = "view"
        if adaptive:
            action = min(
                COST_KB,
                key=lambda name: _score(residual[name], COST_KB[name], budget),
            )
        error = residual[action]
        actions[action] += 1
        errors.append(error)

    n = len(trace)
    total_kb = sum(COST_KB[name] * count for name, count in actions.items())
    over_budget = sum(count for name, count in actions.items() if COST_KB[name] > budget)
    return {
        "mean_kb": total_kb / n,
        "mean_error": sum(errors) / n,
        "outage_rate": sum(e > OUTAGE_THRESHOLD for e in errors) / n,
        "over_budget_rate": over_budget / n,
        "actions": actions,
        "errors": errors,
    }


def simulate(steps: int = 120, seed: int = 42, budget_kb: float = 40.0) -> dict:
    """Compare two policies on the exact same seeded sequence of motion."""
    if type(steps) is not int or not 10 <= steps <= 1000:
        raise ValueError("steps must be an integer from 10 to 1000")
    if type(seed) is not int or not 0 <= seed <= 999999:
        raise ValueError("seed must be an integer from 0 to 999999")
    if type(budget_kb) not in (float, int) or not 5 <= budget_kb <= 200:
        raise ValueError("budget_kb must be a number from 5 to 200")

    rng = random.Random(seed)
    trace = [_motion(rng) for _ in range(steps)]
    return {
        "steps": steps,
        "seed": seed,
        "budget_kb": budget_kb,
        "fixed": _run(trace, budget_kb, adaptive=False),
        "adaptive": _run(trace, budget_kb, adaptive=True),
        "note": NOTE,
    }

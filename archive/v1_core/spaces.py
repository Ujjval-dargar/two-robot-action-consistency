"""Exact enumeration and predictive sampling of missing histories."""
import numpy as np
from .model import bayes_update


class EnumerationLimit(RuntimeError):
    pass


def reconstruct(common, slots, sequences, accuracy):
    """Return posterior beliefs and joint sequence probabilities under common history.

    Sequential conditioning preserves dependence between repeated visits to a cell.
    Shared observations inside the missing window already occur in `common`.
    """
    sequences = np.asarray(sequences, dtype=np.uint8)
    beliefs = np.repeat(np.asarray(common)[None, :], len(sequences), axis=0)
    mass = np.ones(len(sequences))
    for j, slot in enumerate(slots):
        posterior, likelihood = bayes_update(beliefs[:, slot.cell], sequences[:, j], accuracy)
        beliefs[:, slot.cell] = posterior
        mass *= likelihood
    return beliefs, mass


def exact_batches(common, slots, accuracy, batch=128, max_evaluations=65536):
    """Lazy lexicographic binary enumeration; never materialize the product space."""
    p = len(slots)
    total = 1 << p
    for start in range(0, total, batch):
        stop = min(total, start + batch)
        if stop > max_evaluations:
            raise EnumerationLimit(f"Exact enumeration exceeded {max_evaluations} sequences (gap={p})")
        # Python integer conversion supports long gaps before a budget is exhausted.
        sequences = np.asarray([[(i >> (p - 1 - j)) & 1 for j in range(p)]
                                for i in range(start, stop)], dtype=np.uint8).reshape(stop - start, p)
        beliefs, mass = reconstruct(common, slots, sequences, accuracy)
        yield sequences, beliefs, mass


def sample_sequences(common, slots, accuracy, n, rng, distribution="predictive"):
    """Fresh map per sample, one persistent occupancy per cell within a sequence.

    A row-based RNG layout keeps sample prefixes invariant to batching. Uniform
    sampling is available only as a discrete-space ablation.
    """
    p = len(slots)
    if distribution == "uniform":
        return (rng.random((n, p)) < 0.5).astype(np.uint8)
    if distribution != "predictive":
        raise ValueError("Unknown sampling distribution")
    draws = rng.random((n, len(common) + p))
    maps = draws[:, :len(common)] < common
    cells = [s.cell for s in slots]
    truth = maps[:, cells]
    correct = draws[:, len(common):] < accuracy
    return np.where(correct, truth, ~truth).astype(np.uint8)


def shared_rng(seed, time, round_id, owner, robot=None):
    """Owner labels align r's Step 2 with r-prime's Step 3, without private data."""
    keys = [int(seed), int(time), int(round_id), int(owner), 19831]
    if robot is not None:
        keys.append(int(robot))
    return np.random.default_rng(np.random.SeedSequence(keys))

"""Model-specific exact reduction and risk-controlled hybrid verification.

Valid for the supplied independent-cell, constant binary sensor, horizon-one
information objective. This is NOT a generic POMDP history-pruning theorem.
"""
from collections import Counter
from dataclasses import dataclass
from itertools import product, islice
from functools import lru_cache
import math
import numpy as np
from scipy.stats import binom

from .algorithms import SpaceResult, pac_budget
from .spaces import exact_batches, sample_sequences, EnumerationLimit


@lru_cache(maxsize=4096)
def sensor_count_likelihoods(n, accuracy):
    """Model-only lookup; contains no robot observations or posterior state."""
    k = np.arange(n + 1)
    yes, no = binom.pmf(k, n, accuracy), binom.pmf(k, n, 1 - accuracy)
    yes.flags.writeable = no.flags.writeable = False
    return yes, no


@dataclass
class CountSpace:
    cells: tuple
    counts: tuple
    slots: tuple
    posteriors: tuple
    masses: tuple
    size: int

    def beliefs(self, common, keys):
        beliefs = np.repeat(common[None, :], len(keys), axis=0)
        probs = np.ones(len(keys))
        for j, cell in enumerate(self.cells):
            k = keys[:, j]
            beliefs[:, cell] = self.posteriors[j][k]
            probs *= self.masses[j][k]
        return beliefs, probs


def make_count_space(model, common, slots, actions):
    # -2H(b) is common to all actions. One-step gain only uses destination cells.
    relevant = set(actions.ravel().tolist())
    kept = tuple(s for s in slots if s.cell in relevant)
    frequencies = Counter(s.cell for s in kept)
    cells = tuple(sorted(frequencies))
    counts = tuple(frequencies[c] for c in cells)
    posteriors, masses = [], []
    for c, n in zip(cells, counts):
        # Sum the probability of every ordering with k positive readings.
        yes, no = sensor_count_likelihoods(n, model.accuracy)
        occupied = common[c] * yes
        empty = (1 - common[c]) * no
        mass = occupied + empty
        posterior = np.divide(occupied, mass, out=np.full(n + 1, common[c]), where=mass > 0)
        posteriors.append(posterior)
        masses.append(mass)
    return CountSpace(cells, counts, kept, tuple(posteriors), tuple(masses),
                      math.prod(n + 1 for n in counts))


def count_batches(common, space, batch, limit):
    combinations = product(*(range(n + 1) for n in space.counts))
    evaluated = 0
    while keys := list(islice(combinations, batch)):
        evaluated += len(keys)
        if evaluated > limit:
            raise EnumerationLimit(f"Count enumeration exceeded {limit} states (total={space.size})")
        keys = np.asarray(keys, dtype=int).reshape(len(keys), len(space.cells))
        beliefs, mass = space.beliefs(common, keys)
        yield keys, beliefs, mass


def exact_risk_space(model, view, owner, actions, candidate, settings, space=None):
    """Deterministically decide v <= delta, using exact remaining-mass bounds."""
    batches = (count_batches(view.common, space, settings.exact_batch, settings.max_exact)
               if space is not None else
               exact_batches(view.common, view.missing[owner], model.accuracy,
                             settings.exact_batch, settings.max_exact))
    bad = seen = 0.
    count = 0
    for _, beliefs, mass in batches:
        winners = model.winners(beliefs, actions)
        bad += float(mass[winners != candidate].sum())
        seen += float(mass.sum())
        count += len(winners)
        if bad > settings.delta + 1e-12:
            return SpaceResult("reject", count, count, score=bad, engine="exact-risk")
        if bad + max(0., 1 - seen) <= settings.delta + 1e-12:
            return SpaceResult("accept", count, count, score=bad, engine="exact-risk")
    return SpaceResult("accept" if bad <= settings.delta + 1e-12 else "reject",
                       count, count, score=bad, engine="exact-risk")


def cached_sample_space(model, view, actions, candidate, settings, rng, space, sequential):
    """IID predictive histories; reuse winner evaluations for identical count vectors.

    Duplicate draws STILL update evidence individually. Only computation is reused;
    unique states are never treated as equally likely or as independent new draws.
    """
    limit = settings.sample_cap if sequential else pac_budget(settings.delta, settings.eta)
    boundary = math.log(2 / settings.eta)
    fail_step = math.log(settings.delta / settings.good)
    pass_step = math.log((1 - settings.delta) / (1 - settings.good))
    cache = {}
    drawn = used = 0
    score = 0.
    columns = [np.array([j for j, s in enumerate(space.slots) if s.cell == c]) for c in space.cells]
    while drawn < limit:
        n = min(settings.sample_batch, limit - drawn)
        seq = sample_sequences(view.common, space.slots, model.accuracy, n, rng)
        keys = np.column_stack([seq[:, ix].sum(axis=1) for ix in columns]).astype(int)
        unique = list(dict.fromkeys(tuple(int(v) for v in row) for row in keys))
        new = [key for key in unique if key not in cache]
        if new:
            beliefs, _ = space.beliefs(view.common, np.asarray(new))
            cache.update(zip(new, model.winners(beliefs, actions).tolist()))
        drawn += n
        for key in keys:
            used += 1
            violation = cache[tuple(key)] != candidate
            if not sequential and violation:
                return SpaceResult("reject", len(cache), used, engine="sample-pac", draws=drawn)
            if sequential:
                score += fail_step if violation else pass_step
                if score <= -boundary or score >= boundary:
                    return SpaceResult("accept" if score <= -boundary else "reject", len(cache), used,
                                       score=score, engine="sample-sprt", draws=drawn)
    return SpaceResult("inconclusive" if sequential else "accept", len(cache), used,
                       score=score, engine="sample-sprt" if sequential else "sample-pac", draws=drawn)


def improved_space(model, view, owner, actions, candidate, settings, rng, method):
    if settings.distribution != "predictive":
        raise ValueError("Risk/count hybrids require predictive sampling")
    if method == "risk":
        r = exact_risk_space(model, view, owner, actions, candidate, settings)
        r.raw_slots = len(view.missing[owner])
        r.relevant_slots = r.raw_slots
        r.state_count = 1 << r.raw_slots
        return r
    space = make_count_space(model, view.common, view.missing[owner], actions)
    if method == "riskcount" or space.size <= settings.hybrid_exact_states or not space.slots:
        r = exact_risk_space(model, view, owner, actions, candidate, settings, space)
    else:
        r = cached_sample_space(model, view, actions, candidate, settings, rng, space,
                                sequential=method == "hybridsprt")
    r.raw_slots = len(view.missing[owner])
    r.relevant_slots = len(space.slots)
    r.state_count = space.size
    return r

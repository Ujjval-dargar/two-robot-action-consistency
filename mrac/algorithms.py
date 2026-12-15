"""Exact, relaxed, deterministic-bound and proposed sampled local verifiers."""
from dataclasses import dataclass, field
import math
import numpy as np
from .spaces import exact_batches, reconstruct, sample_sequences, shared_rng


@dataclass
class Settings:
    delta: float = 0.05
    eta: float = 0.05
    good: float = 0.01
    sample_cap: int = 500
    relaxation: float = 0.05
    exact_batch: int = 128
    sample_batch: int = 16
    max_exact: int = 65536
    distribution: str = "predictive"
    shared_randomness: bool = True
    hybrid_exact_states: int = 64

    def __post_init__(self):
        if not 0 < self.good < self.delta < 1:
            raise ValueError("Require 0 < good < delta < 1")
        if not 0 < self.eta < 1 or not 0 <= self.relaxation < 1:
            raise ValueError("Invalid error or relaxation setting")
        if min(self.sample_cap, self.exact_batch, self.sample_batch, self.max_exact) < 1:
            raise ValueError("Budgets must be positive")
        if self.hybrid_exact_states < 0:
            raise ValueError("Hybrid state cutoff must be nonnegative")


@dataclass
class SpaceResult:
    status: str
    evaluated: int
    used: int
    support: np.ndarray | None = None
    unanimous: int | None = None
    lower: np.ndarray | None = None
    upper: np.ndarray | None = None
    score: float | None = None
    engine: str = "legacy"
    raw_slots: int = 0
    relevant_slots: int = 0
    state_count: int = 0
    draws: int = 0


@dataclass
class Decision:
    candidate: int
    status: str
    spaces: dict[int, SpaceResult] = field(default_factory=dict)
    send_own: bool = False
    j_evaluations: int = 0

    @property
    def evaluations(self):
        return sum(s.evaluated for s in self.spaces.values())

    @property
    def used_samples(self):
        return sum(s.used for s in self.spaces.values())


def pac_budget(delta, eta):
    """Sufficient zero-failure budget per space for TWO local checks."""
    return math.ceil(math.log(2 / eta) / delta)


def relaxed_mask(masses, relaxation, tolerance=1e-12):
    # Resolve equal top masses with the same deterministic action order.
    rank = int(np.flatnonzero(masses >= masses.max() - tolerance)[0])
    mask = masses > 1 - relaxation + tolerance
    mask[rank] = True
    return mask


def exhaustive_space(model, view, owner, actions, candidate, settings, relaxed=False):
    mass = np.zeros(len(actions))
    seen = set()
    count = 0
    for _, beliefs, probs in exact_batches(view.common, view.missing[owner], model.accuracy,
                                           settings.exact_batch, settings.max_exact):
        winners = model.winners(beliefs, actions)
        seen.update(winners.tolist())
        mass += np.bincount(winners, weights=probs, minlength=len(actions))
        count += len(winners)
    if not np.isclose(mass.sum(), 1, atol=1e-10):
        raise ArithmeticError("Predictive sequence masses do not sum to one")
    mass /= mass.sum()
    unanimous = next(iter(seen)) if len(seen) == 1 else None
    passed = relaxed_mask(mass, settings.relaxation, model.tie_tolerance)[candidate] if relaxed else unanimous == candidate
    return SpaceResult("accept" if passed else "reject", count, count, mass, unanimous, mass.copy(), mass.copy())


def bounded_relaxed_space(model, view, owner, actions, candidate, settings):
    """R-VERIFYAC-SIMP: exact partial masses, refined until the predicate resolves.

    A sorted-by-probability pass would itself enumerate the space, so the baseline
    uses a deterministic lexicographic sequence order. Ties finish by full enumeration.
    """
    lower = np.zeros(len(actions))
    count = 0
    threshold = 1 - settings.relaxation
    total = 1 << len(view.missing[owner])
    for _, beliefs, probs in exact_batches(view.common, view.missing[owner], model.accuracy,
                                           settings.exact_batch, settings.max_exact):
        winners = model.winners(beliefs, actions)
        lower += np.bincount(winners, weights=probs, minlength=len(actions))
        count += len(winners)
        remaining = max(0., 1 - lower.sum())
        upper = np.minimum(1., lower + remaining)
        if count == total:
            lower /= lower.sum()
            passed = relaxed_mask(lower, settings.relaxation, model.tie_tolerance)[candidate]
            return SpaceResult("accept" if passed else "reject", count, count,
                               lower.copy(), lower=lower.copy(), upper=lower.copy())
        others = np.arange(len(actions)) != candidate
        certain_rank = lower[candidate] > upper[others].max(initial=-1.) + model.tie_tolerance
        certain_not_rank = lower[others].max(initial=-1.) > upper[candidate] + model.tie_tolerance
        if certain_rank or lower[candidate] > threshold + model.tie_tolerance:
            return SpaceResult("accept", count, count, lower=lower.copy(), upper=upper)
        if certain_not_rank and upper[candidate] <= threshold + model.tie_tolerance:
            return SpaceResult("reject", count, count, lower=lower.copy(), upper=upper)
    raise AssertionError("Empty enumeration")


def sampled_space(model, view, owner, actions, candidate, settings, rng, sequential=False):
    slots = view.missing[owner]
    if not slots:
        winner = int(model.winners(view.common, actions)[0])
        return SpaceResult("accept" if winner == candidate else "reject", 1, 1, unanimous=winner)
    limit = settings.sample_cap if sequential else pac_budget(settings.delta, settings.eta)
    score = 0.
    boundary = math.log(2 / settings.eta)
    fail_increment = math.log(settings.delta / settings.good)
    pass_increment = math.log((1 - settings.delta) / (1 - settings.good))
    evaluated = used = 0
    while evaluated < limit:
        n = min(settings.sample_batch, limit - evaluated)
        sequences = sample_sequences(view.common, slots, model.accuracy, n, rng, settings.distribution)
        beliefs, _ = reconstruct(view.common, slots, sequences, model.accuracy)
        winners = model.winners(beliefs, actions)
        evaluated += n  # Include all vectorized work even if a prefix decides.
        for winner in winners:
            used += 1
            violation = winner != candidate
            if not sequential and violation:
                return SpaceResult("reject", evaluated, used)
            if sequential:
                score += fail_increment if violation else pass_increment
                if score >= boundary:
                    return SpaceResult("reject", evaluated, used, score=score)
                if score <= -boundary:
                    return SpaceResult("accept", evaluated, used, score=score)
    return SpaceResult("inconclusive" if sequential else "accept", evaluated, used, score=score)


def early_exact_space(model, view, owner, actions, candidate, settings):
    """Decision-only exact baseline with early rejection, without send-rule metadata."""
    count = 0
    for _, beliefs, _ in exact_batches(view.common, view.missing[owner], model.accuracy,
                                       settings.sample_batch, settings.max_exact):
        winners = model.winners(beliefs, actions)
        count += len(winners)
        failures = np.flatnonzero(winners != candidate)
        if len(failures):
            return SpaceResult("reject", count, count - len(winners) + int(failures[0]) + 1)
    return SpaceResult("accept", count, count)


def hoeffding_space(model, view, owner, actions, candidate, settings, rng):
    """Controlled comparator, not the full extended paper's Section 6.2 algorithm.

    Radius <= delta/2, eta/2 per space. Draws are independent complete trajectories,
    avoiding the shared-latent nested-sample dependence of some estimators.
    """
    n = math.ceil(2 * math.log(2 / settings.eta) / settings.delta ** 2)
    violations = 0
    slots = view.missing[owner]
    if not slots:
        return early_exact_space(model, view, owner, actions, candidate, settings)
    for start in range(0, n, settings.exact_batch):
        size = min(settings.exact_batch, n - start)
        seq = sample_sequences(view.common, slots, model.accuracy, size, rng, settings.distribution)
        beliefs, _ = reconstruct(view.common, slots, seq, model.accuracy)
        violations += int(np.sum(model.winners(beliefs, actions) != candidate))
    upper = violations / n + math.sqrt(math.log(2 / settings.eta) / (2 * n))
    return SpaceResult("accept" if upper <= settings.delta else "reject", n, n)


def verify(model, view, method, settings=None, seed=0, time=0, round_id=0):
    """Only private observations of the caller enter this local decision."""
    settings = settings or Settings()
    actions = model.actions(view.positions)
    candidate = int(model.winners(view.belief(model), actions)[0])
    out = Decision(candidate, "accept")
    for owner in (1 - view.robot, view.robot):  # Steps 2 and 3.
        if method in ("exact", "relaxed"):
            result = exhaustive_space(model, view, owner, actions, candidate, settings, method == "relaxed")
        elif method == "simp":
            result = bounded_relaxed_space(model, view, owner, actions, candidate, settings)
        elif method == "exact_early":
            result = early_exact_space(model, view, owner, actions, candidate, settings)
        elif method in ("risk", "riskcount", "hybridpac", "hybridsprt"):
            from .improved import improved_space
            rng = shared_rng(seed, time, round_id, owner,
                             None if settings.shared_randomness else view.robot)
            result = improved_space(model, view, owner, actions, candidate, settings, rng, method)
        elif method in ("pac", "sprt", "hoeffding"):
            rng = shared_rng(seed, time, round_id, owner,
                             None if settings.shared_randomness else view.robot)
            result = (hoeffding_space(model, view, owner, actions, candidate, settings, rng)
                      if method == "hoeffding" else
                      sampled_space(model, view, owner, actions, candidate, settings, rng, method == "sprt"))
        else:
            raise ValueError(f"Unknown verifier {method}")
        out.spaces[owner] = result
        if result.status != "accept":
            out.status = result.status
            # Exact EnforceAC needs both results for its selective send rules.
            if method != "exact":
                break
    if method == "exact":
        own = out.spaces[view.robot]
        other = out.spaces[1 - view.robot]
        out.send_own = (own.status == "reject" or
                        (other.unanimous is not None and other.unanimous != candidate))
    else:
        out.send_own = out.status != "accept"
    out.j_evaluations = (1 + out.evaluations) * len(actions)
    return out


def exact_violation_masses(model, view, candidate, settings=None):
    settings = settings or Settings()
    actions = model.actions(view.positions)
    return [1 - exhaustive_space(model, view, o, actions, candidate, settings).support[candidate]
            for o in range(2)]

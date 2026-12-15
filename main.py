"""Two-robot search with Sample Vote, Packet Cost and three comparison policies."""
import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from statistics import mean
from time import perf_counter

import numpy as np
from scipy.special import xlogy


# Grid, sensor model and shared observation history
def entropy(p):
    """Independent Bernoulli entropy in nats, including endpoints."""
    p = np.asarray(p, dtype=float)
    return -xlogy(p, p) - xlogy(1 - p, 1 - p)


def update_belief(p, z, accuracy):
    p = np.asarray(p, dtype=float)
    z = np.asarray(z)
    l1 = np.where(z == 1, accuracy, 1 - accuracy)
    l0 = 1 - l1
    probability = p * l1 + (1 - p) * l0
    return p * l1 / probability, probability


@dataclass(frozen=True)
class Observation:
    time: int
    robot: int
    cell: int
    value: int

    @property
    def key(self):
        return self.time, self.robot


@dataclass(frozen=True)
class MissingSlot:
    """Public timestamp and position, deliberately no observed value."""
    time: int
    robot: int
    cell: int


@dataclass
class LocalView:
    robot: int
    common: np.ndarray
    private: tuple[Observation, ...]
    missing: tuple[tuple[MissingSlot, ...], tuple[MissingSlot, ...]]
    positions: tuple[int, int]

    def belief(self, model):
        belief = self.common.copy()
        for obs in self.private:
            assert obs.robot == self.robot
            belief[obs.cell], _ = update_belief(belief[obs.cell], obs.value, model.accuracy)
        return belief


@dataclass(frozen=True)
class GridModel:
    width: int = 5
    height: int = 5
    accuracy: float = 0.85
    moves: int = 4
    tie_tolerance: float = 1e-12

    def __post_init__(self):
        if self.width < 2 or self.height < 2:
            raise ValueError("Grid dimensions must be >= 2")
        if not 0.5 < self.accuracy < 1:
            raise ValueError("Sensor accuracy must be strictly between 0.5 and 1")
        if self.moves not in (4, 8):
            raise ValueError("Use four or eight motion primitives")

    @property
    def cells(self):
        return self.width * self.height

    def destinations(self, cell):
        row, col = divmod(cell, self.width)
        directions = [(-1, 0), (1, 0), (0, 1), (0, -1)]
        if self.moves == 8:
            directions += [(-1, 1), (-1, -1), (1, -1), (1, 1)]
        return [rr * self.width + cc for dr, dc in directions
                if 0 <= (rr := row + dr) < self.height
                and 0 <= (cc := col + dc) < self.width]

    def actions(self, positions):
        # Each action contains the next cell of robot 0 and robot 1.
        # Co-location is allowed: this is information gathering, not collision avoidance.
        return np.asarray(list(product(*(self.destinations(c) for c in positions))), dtype=int)

    def information_gain(self, beliefs, actions):
        p = np.atleast_2d(beliefs)
        a = self.accuracy
        one = entropy((1 - a) + (2 * a - 1) * p) - entropy(a)
        # Two independent sensor errors observe the SAME latent cell occupancy.
        q11 = p * a * a + (1 - p) * (1 - a) ** 2
        q00 = p * (1 - a) ** 2 + (1 - p) * a * a
        q01 = a * (1 - a)
        two = -xlogy(q11, q11) - xlogy(q00, q00) - 2 * xlogy(q01, q01) - 2 * entropy(a)
        gains = one[:, actions[:, 0]] + one[:, actions[:, 1]]
        same = actions[:, 0] == actions[:, 1]
        gains[:, same] = two[:, actions[same, 0]]
        return gains

    def objective(self, beliefs, actions):
        # J = -H(b) - E[H(b_next)] = -2H(b) + information gain.
        p = np.atleast_2d(beliefs)
        return -2 * entropy(p).sum(axis=1)[:, None] + self.information_gain(p, actions)

    def winners(self, beliefs, actions):
        gains = self.information_gain(beliefs, actions)
        # A fixed global action order plus tolerance handles numerical near-ties.
        return (gains >= gains.max(axis=1)[:, None] - self.tie_tolerance).argmax(axis=1)


class HistoryLedger:
    """Simulation transport state. Verifiers receive LocalView, never this object."""
    def __init__(self, prior, positions):
        self.common = np.asarray(prior, dtype=float).copy()
        self.private = [[], []]
        self.shared_ids = set()
        self.positions = tuple(positions)

    def add(self, observation):
        if observation.key in self.shared_ids or any(o.key == observation.key for o in self.private[observation.robot]):
            raise ValueError("Duplicate observation")
        self.private[observation.robot].append(observation)

    def view(self, robot):
        missing = tuple(tuple(MissingSlot(o.time, o.robot, o.cell) for o in history)
                        for history in self.private)
        return LocalView(robot, self.common.copy(), tuple(self.private[robot]), missing, self.positions)

    def share(self, robot, model, count=None):
        n = len(self.private[robot]) if count is None else min(count, len(self.private[robot]))
        records = self.private[robot][:n]
        for obs in records:
            self.common[obs.cell], _ = update_belief(self.common[obs.cell], obs.value, model.accuracy)
            self.shared_ids.add(obs.key)
        del self.private[robot][:n]
        return n

    def synchronize(self, model):
        # One data packet per nonempty direction, carrying all unsent observations.
        messages = sum(bool(h) for h in self.private)
        records = sum(self.share(r, model) for r in range(2))
        return messages, records


# Exhaustive and predictive histories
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
        posterior, likelihood = update_belief(beliefs[:, slot.cell], sequences[:, j], accuracy)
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


# Original verification and bundled communication baseline
def verify_ac(model, view, actions):
    """Return the local plan, exhaustive agreement and ENFORCEAC sender flag."""
    choice = int(model.winners(view.belief(model), actions)[0])
    possible = []
    for slots in view.missing:
        winners = set()
        for _, beliefs, _ in exact_batches(view.common, slots, model.accuracy):
            winners.update(model.winners(beliefs, actions).tolist())
        possible.append(winners)
    own, other = possible[view.robot], possible[1 - view.robot]
    agreed = own == other == {choice}
    send = own != {choice} or (len(other) == 1 and choice not in other)
    return choice, agreed, send


def enforce_ac(model, ledger, actions, blocked):
    """Recheck VERIFYAC after each selected sender shares all pending readings."""
    packets = records = 0
    for _ in range(3):
        views = [ledger.view(i) for i in range(2)]
        checks = [verify_ac(model, v, actions) for v in views]
        choices = [c for c, _, _ in checks]
        if blocked or all(ok for _, ok, _ in checks):
            return choices, packets, records
        senders = [i for i, (_, _, send) in enumerate(checks) if send and views[i].private]
        if not senders:
            raise RuntimeError("ENFORCEAC could not resolve disagreement")
        for i in senders:
            records += ledger.share(i, model)
            packets += 1
    raise RuntimeError("ENFORCEAC did not terminate")


# Sampling candidates
def best(gain, tolerance):
    """Accept every joint action tied for the maximum information gain."""
    return gain >= gain.max(axis=1, keepdims=True) - tolerance


def simulate_pair(model, view, actions, slots, rng, count, include_combined=False):
    """Return each robot's optimal-action masks for paired predictive histories."""
    readings = sample_sequences(view.common, slots[0] + slots[1], model.accuracy, count, rng)
    split = len(slots[0])

    def acceptable(history, values):
        beliefs, _ = reconstruct(view.common, history, values, model.accuracy)
        return best(model.information_gain(beliefs, actions), model.tie_tolerance)

    a = acceptable(slots[0], readings[:, :split])
    b = acceptable(slots[1], readings[:, split:])
    combined = acceptable(slots[0] + slots[1], readings) if include_combined else None
    return a, b, combined


def sample_vote(model, view, actions, slots, rng, draws=32):
    """Candidate 1. Each simulated robot votes for all its tied best actions."""
    a, b, _ = simulate_pair(model, view, actions, slots, rng, draws)
    return (a.astype(int) + b).sum(axis=0)


def packet_cost(model, view, actions, slots, rng):
    """Candidate 2. Score packets saved relative to sending two packets."""
    total = np.zeros(len(actions), dtype=int)
    draws = 0
    for count in (8, 24, 32):  # Cumulative budgets of 8, 32 and 64.
        a, b, combined = simulate_pair(model, view, actions, slots, rng, count, True)
        rows = np.arange(count)
        # After a single transmission the receiver may still need to reply.
        a_accepts_after_b = combined[rows, b.argmax(1), None]
        b_accepts_after_a = combined[rows, a.argmax(1), None]
        saved = (2 * (a & b) + (a & ~b & a_accepts_after_b)
                 + (b & ~a & b_accepts_after_a))
        total += saved.sum(axis=0)
        draws += count
        # Stop for zero observed cost or a lead of one packet per pair.
        if total.max() == 2 * draws or total.max() - np.sort(total)[-2] >= draws:
            break
    return total


def propose(model, view, actions, seed, step, method):
    """Both robots can construct this proposal from public information."""
    base = int(model.winners(view.common, actions)[0])
    relevant = set(actions.ravel())
    slots = [tuple(s for s in h if s.cell in relevant) for h in view.missing]
    if not any(slots):
        return base
    rng = shared_rng(seed, step, 0, 7)
    if method == "cost":
        total = packet_cost(model, view, actions, slots, rng)
    else:
        total = sample_vote(model, view, actions, slots, rng, 1 if method == "vote1" else 32)
    return base if total[base] == total.max() else int(total.argmax())


def plan(model, ledger, method, seed, step, blocked):
    """Return both local actions, delivered packet count and readings sent."""
    actions = model.actions(ledger.positions)
    packets = records = 0
    if method in ("never", "always"):
        if method == "always" and not blocked:
            packets, records = ledger.synchronize(model)
        choices = [int(model.winners(ledger.view(i).belief(model), actions)[0])
                   for i in range(2)]
        return choices, packets, records

    if method == "exact_all":
        return enforce_ac(model, ledger, actions, blocked)

    for exchange in range(3):
        views = [ledger.view(i) for i in range(2)]
        refs = [int(model.winners(v.common, actions)[0]) if exchange else
                propose(model, v, actions, seed, step, method) for v in views]
        assert refs[0] == refs[1]
        choices, senders = [], []
        for i, v in enumerate(views):
            gain = model.information_gain(v.belief(model), actions)
            ok = best(gain, model.tie_tolerance)[0]
            choices.append(refs[i] if ok[refs[i]] else int(ok.argmax()))
            if choices[i] != refs[i]:
                assert v.private
                senders.append(i)
        if blocked or not senders:
            return choices, packets, records
        for i in senders:
            records += ledger.share(i, model)
            packets += 1
    raise RuntimeError("Exchange did not terminate")


# Experiment settings and execution
# Blocked steps, moves, informative prior
CASES = {"A": (0, 4, False), "B": (0, 4, True), "C": (0, 8, False),
         "D": (0, 8, True), "E": (20, 8, False), "F": (20, 8, True),
         "G": (30, 8, False)}
METHODS = {"never": "Baseline-II", "always": "Baseline-I", "exact_all": "ENFORCEAC",
           "vote": "Sample Vote", "cost": "Packet Cost", "vote1": "Vote (1 pair)"}


def run_simulation(case, method, seed):
    if method not in METHODS:
        raise ValueError(method)
    outages, moves, informative = CASES[case]
    model = GridModel(moves=moves)
    blocked = set(np.random.default_rng(seed + 404).choice(200, outages, replace=False))
    rng = np.random.default_rng(np.random.SeedSequence([seed, 701]))
    world = rng.random(model.cells) < 0.30
    noise = rng.random((200, 2, model.cells))
    prior = np.where(world, 0.7, 0.3) if informative else np.full(model.cells, 0.5)
    ledger = HistoryLedger(prior, (0, model.cells - 1))
    disagreements = packets = records = 0
    seconds = 0.0
    for step in range(200):
        for i, cell in enumerate(ledger.positions):
            truth = world[cell]
            value = truth if noise[step, i, cell] < model.accuracy else not truth
            ledger.add(Observation(step, i, cell, int(value)))
        start = perf_counter()
        choices, sent, readings = plan(model, ledger, method, seed + 100003, step,
                                       step in blocked)
        seconds += perf_counter() - start
        assert step not in blocked or sent == 0
        different = choices[0] != choices[1]
        assert method == "never" or step in blocked or not different
        disagreements += int(different)
        packets += sent
        records += readings
        actions = model.actions(ledger.positions)
        ledger.positions = tuple(int(actions[choices[i], i]) for i in range(2))
    return disagreements, packets, records, seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=[*CASES, "all"], default="A")
    parser.add_argument("--seeds", type=int, choices=range(1, 21), default=1)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--outdir", type=Path, default=Path("results"))
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    cases = CASES if args.case == "all" else [args.case]
    seeds = range(30, 30 + args.seeds)
    tasks = list(product(cases, METHODS, seeds))
    args.outdir.mkdir(parents=True, exist_ok=True)
    metrics = ["not_ac", "comm", "readings", "planning_seconds"]
    summary = []
    print("Case  Method          Not-AC     COMM  Readings  Seconds")
    with ProcessPoolExecutor(args.workers) as pool:
        results = pool.map(run_simulation, *zip(*tasks))
        with (args.outdir / "missions.csv").open("w", newline="", encoding="utf8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["case", "method", "seed", *metrics])
            for case, method in product(cases, METHODS):
                values = []
                for seed in seeds:
                    row = next(results)
                    writer.writerow([case, method, seed, *row])
                    values.append(row)
                averages = dict(zip(metrics, map(mean, zip(*values))))
                summary.append(dict(case=case, method=method, name=METHODS[method],
                                    missions=len(values), **averages))
                errors, packets, readings, seconds = averages.values()
                print(f"{case:5} {METHODS[method]:14} {errors:7.2f} {packets:8.2f} "
                      f"{readings:9.2f} {seconds:8.3f}", flush=True)
    (args.outdir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(f"Saved missions.csv and summary.json in {args.outdir}")


if __name__ == "__main__":
    main()

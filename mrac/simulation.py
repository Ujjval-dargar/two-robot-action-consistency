"""Matched 200-step search missions from the seven report settings."""
from time import perf_counter
import numpy as np

from .algorithms import plan
from .model import GridModel, HistoryLedger, Observation

# Blocked steps, moves, informative prior
CASES = {"A": (0, 4, False), "B": (0, 4, True), "C": (0, 8, False),
         "D": (0, 8, True), "E": (20, 8, False), "F": (20, 8, True),
         "G": (30, 8, False)}
METHODS = {"never": "Baseline-II", "always": "Baseline-I", "exact_all": "ENFORCEAC",
           "vote": "Sample Vote", "cost": "Packet Cost", "vote1": "Vote (1 pair)"}


def run(case, method, seed):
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

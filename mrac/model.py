"""Finite occupancy-grid model and exact horizon-one information objective.

The model follows IROS 2024 Section IV-A. Grid size, sensor accuracy, legal
boundary moves and deterministic ties are explicit reproduction choices.
"""
from dataclasses import dataclass
from itertools import product

import numpy as np
from scipy.special import xlogy


def entropy(p):
    """Independent Bernoulli entropy in nats, including endpoints."""
    p = np.asarray(p, dtype=float)
    return -xlogy(p, p) - xlogy(1 - p, 1 - p)


def bayes_update(p, z, accuracy):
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
            belief[obs.cell], _ = bayes_update(belief[obs.cell], obs.value, model.accuracy)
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
            self.common[obs.cell], _ = bayes_update(self.common[obs.cell], obs.value, model.accuracy)
            self.shared_ids.add(obs.key)
        del self.private[robot][:n]
        return n

    def synchronize(self, model):
        # One data packet per nonempty direction, carrying all unsent observations.
        messages = sum(bool(h) for h in self.private)
        records = sum(self.share(r, model) for r in range(2))
        return messages, records

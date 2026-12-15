"""Two sampling rules for selecting a common two-robot plan."""
import numpy as np

from .spaces import reconstruct, sample_sequences, shared_rng


def best(gain, tolerance):
    """Accept every joint action tied for the maximum information gain."""
    return gain >= gain.max(axis=1, keepdims=True) - tolerance


def scores(model, view, actions, slots, rng, count, packet_cost):
    # Each pair shares one hypothetical map, including repeated cell visits.
    readings = sample_sequences(view.common, slots[0] + slots[1], model.accuracy, count, rng)
    split = len(slots[0])

    def acceptable(history, values):
        beliefs, _ = reconstruct(view.common, history, values, model.accuracy)
        return best(model.information_gain(beliefs, actions), model.tie_tolerance)

    a = acceptable(slots[0], readings[:, :split])
    b = acceptable(slots[1], readings[:, split:])
    if not packet_cost:
        return a.astype(int) + b

    # Maximize packets saved relative to sending both packets.
    # If only B sends, A checks B's first maximizer against the combined map.
    combined = acceptable(slots[0] + slots[1], readings)
    rows = np.arange(count)
    a_accepts_after_b = combined[rows, b.argmax(1), None]
    b_accepts_after_a = combined[rows, a.argmax(1), None]
    return (2 * (a & b) + (a & ~b & a_accepts_after_b)
            + (b & ~a & b_accepts_after_a))


def propose(model, view, actions, seed, step, method):
    """Use shared locations and probabilities, never private observation values."""
    base = int(model.winners(view.common, actions)[0])
    relevant = set(actions.ravel())
    slots = [tuple(s for s in h if s.cell in relevant) for h in view.missing]
    if not any(slots):
        return base

    rng = shared_rng(seed, step, 0, 7)
    cost = method == "cost"
    batches = (8, 24, 32) if cost else (1,) if method == "vote1" else (32,)
    total = np.zeros(len(actions), dtype=int)
    draws = 0
    for count in batches:
        total += scores(model, view, actions, slots, rng, count, cost).sum(axis=0)
        draws += count
        # Stop at 8 or 32 pairs if cost is zero or the lead is at least
        # one packet per pair. Otherwise use all 64 paired draws.
        if cost and (total.max() == 2 * draws or total.max() - np.sort(total)[-2] >= draws):
            break
    return base if total[base] == total.max() else int(total.argmax())

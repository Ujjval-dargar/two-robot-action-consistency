"""Decision rules and packet delivery for the two-robot simulator."""

from .candidates import best, propose
from .spaces import exact_batches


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

    # Each sender clears all its pending observations before the next round.
    for exchange in range(3):
        views = [ledger.view(i) for i in range(2)]
        if method == "exact_all":
            checks = [verify_ac(model, v, actions) for v in views]
            choices = [c for c, _, _ in checks]
            if all(ok for _, ok, _ in checks):
                return choices, packets, records
            senders = [i for i, (_, _, send) in enumerate(checks)
                       if send and views[i].private]
            if not senders:
                raise RuntimeError("ENFORCEAC could not resolve disagreement")
        else:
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

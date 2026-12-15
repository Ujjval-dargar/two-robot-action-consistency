"""Closed-loop experiments with explicit transport accounting and shared seeds."""
from dataclasses import asdict
from time import perf_counter
import numpy as np

from .algorithms import Settings, verify
from .model import GridModel, HistoryLedger, Observation, bayes_update, entropy
from .spaces import EnumerationLimit

POLICIES = ("always", "never", "exact_selective", "exact_sync", "relaxed_sync",
            "simp_sync", "pac_sync", "sprt_sync")
IMPROVED_POLICIES = ("risk_sync", "riskcount_sync", "hybridpac_sync", "hybridsprt_sync")
BUNDLED_POLICIES = tuple(m + "_bundle" for m in ("exact", "simp", "hybridpac", "hybridsprt"))


def plan(model, ledger, policy, settings, seed, time, blocked=False):
    actions = model.actions(ledger.positions)
    stats = dict(data_messages=0, control_messages=0, attempted_messages=0, records=0,
                 verifier_evaluations=0, j_evaluations=0, used_samples=0, rounds=0,
                 inconclusive=0, conflicting_accepts=0, rejection_events=0,
                 exact_risk_spaces=0, sampled_spaces=0, pruned_readings=0, sample_draws=0)

    def actual_choices():
        return [int(model.winners(ledger.view(r).belief(model), actions)[0]) for r in range(2)]

    if policy == "always":
        stats["attempted_messages"] = sum(bool(h) for h in ledger.private)
        if not blocked:
            stats["data_messages"], stats["records"] = ledger.synchronize(model)
        return actual_choices(), stats
    if policy == "never":
        return actual_choices(), stats
    if policy not in POLICIES + IMPROVED_POLICIES + BUNDLED_POLICIES + ("exact_all",):
        raise ValueError(policy)
    method = policy.split("_")[0]
    max_rounds = sum(len(h) for h in ledger.private) + 1
    for round_id in range(max_rounds):
        results = [verify(model, ledger.view(r), method, settings, seed, time, round_id)
                   for r in range(2)]
        stats["rounds"] += 1
        stats["verifier_evaluations"] += sum(d.evaluations for d in results)
        stats["used_samples"] += sum(d.used_samples for d in results)
        stats["j_evaluations"] += sum(d.j_evaluations for d in results)
        stats["inconclusive"] += sum(d.status == "inconclusive" for d in results)
        for decision in results:
            for result in decision.spaces.values():
                stats["exact_risk_spaces"] += result.engine == "exact-risk"
                stats["sampled_spaces"] += result.engine.startswith("sample-")
                stats["pruned_readings"] += result.raw_slots - result.relevant_slots
                stats["sample_draws"] += result.draws
        choices = [d.candidate for d in results]
        if all(d.status == "accept" for d in results):
            stats["conflicting_accepts"] += choices[0] != choices[1]
            if method == "exact" and choices[0] != choices[1]:
                raise AssertionError("Exact verifier accepted conflicting actions")
            return choices, stats
        stats["rejection_events"] += 1
        if policy in ("exact_selective", "exact_all"):
            # Both robots decide independently before any observation moves to common history.
            senders = [r for r, d in enumerate(results) if d.send_own and ledger.private[r]]
            if not senders:
                raise AssertionError("ENFORCEAC made no progress")
            stats["attempted_messages"] += len(senders)
            if blocked:
                return choices, stats
            for r in senders:
                stats["records"] += ledger.share(r, model, count=1 if policy=="exact_selective" else None)
                stats["data_messages"] += 1
        elif policy in BUNDLED_POLICIES:
            # Each rejecting robot opens the exchange with its own data packet.
            # An accepting peer replies only after receiving that packet.
            initiators = [r for r,d in enumerate(results) if d.status != "accept"]
            stats["attempted_messages"] += len(initiators)
            if blocked:
                return choices, stats
            for r in initiators:
                if ledger.private[r]:
                    stats["data_messages"] += 1
                    stats["records"] += ledger.share(r, model)
                else:
                    stats["control_messages"] += 1
            for r in (0, 1):
                if r not in initiators and ledger.private[r]:
                    stats["attempted_messages"] += 1
                    stats["data_messages"] += 1
                    stats["records"] += ledger.share(r, model)
            return actual_choices(), stats
        else:
            # Deliberately common integration policy for exact/relaxed/sampled comparison.
            # Each rejecting robot sends a one-way synchronization request.
            requests = sum(d.status != "accept" for d in results)
            stats["attempted_messages"] += requests
            if blocked:
                return choices, stats
            stats["control_messages"] += requests
            messages, records = ledger.synchronize(model)
            stats["data_messages"] += messages
            stats["attempted_messages"] += messages
            stats["records"] += records
            return actual_choices(), stats
    raise AssertionError("Finite communication progress bound exceeded")


def run_episode(policy, seed=0, steps=200, model=None, settings=None, blocked_steps=(),
                trace=False, prior_mode="maximum_entropy"):
    model = model or GridModel()
    settings = settings or Settings()
    rng = np.random.default_rng(np.random.SeedSequence([seed, 701]))
    world = rng.random(model.cells) < 0.30
    noise = rng.random((steps, 2, model.cells))
    prior = np.full(model.cells, 0.5)
    if prior_mode == "informative_synthetic":
        prior = np.where(world, 0.7, 0.3)
    elif prior_mode != "maximum_entropy":
        raise ValueError(prior_mode)
    ledger = HistoryLedger(prior, (0, model.cells - 1))
    evaluator_belief = prior.copy()  # Evaluation only, never supplied to a planner.
    totals = dict(data_messages=0, control_messages=0, attempted_messages=0, records=0,
                  verifier_evaluations=0, j_evaluations=0, used_samples=0, rounds=0,
                  inconclusive=0, conflicting_accepts=0, rejection_events=0,
                  exact_risk_spaces=0, sampled_spaces=0, pruned_readings=0, sample_draws=0)
    rows, latencies, entropies = [], [], []
    disagreement = 0
    started = perf_counter()
    status = "complete"
    error = ""
    for time in range(steps):
        for r, cell in enumerate(ledger.positions):
            z = int(world[cell] if noise[time, r, cell] < model.accuracy else not world[cell])
            obs = Observation(time, r, cell, z)
            ledger.add(obs)
            evaluator_belief[cell], _ = bayes_update(evaluator_belief[cell], z, model.accuracy)
        before = perf_counter()
        gaps = [len(h) for h in ledger.private]
        try:
            choices, stats = plan(model, ledger, policy, settings, seed + 100003, time,
                                  blocked=time in blocked_steps)
        except EnumerationLimit as exc:
            status, error = "resource_limit", str(exc)
            break
        elapsed = perf_counter() - before
        actions = model.actions(ledger.positions)
        selected = (int(actions[choices[0], 0]), int(actions[choices[1], 1]))
        different = choices[0] != choices[1]
        disagreement += int(different)
        for key in totals:
            totals[key] += stats[key]
        current_entropy = float(entropy(evaluator_belief).sum())
        entropies.append(current_entropy)
        latencies.append(elapsed)
        if trace:
            rows.append(dict(time=time, robot0=ledger.positions[0], robot1=ledger.positions[1],
                             next0=selected[0], next1=selected[1], action0=choices[0], action1=choices[1],
                             disagreement=int(different), entropy=current_entropy,
                             gap0=gaps[0], gap1=gaps[1], latency_ms=1000 * elapsed, **stats))
        ledger.positions = selected
    summary = dict(policy=policy, seed=seed, status=status, error=error, requested_steps=steps,
                   completed_steps=len(latencies), disagreements=disagreement,
                   delivered_messages=totals["data_messages"] + totals["control_messages"],
                   final_entropy=entropies[-1] if entropies else float(entropy(prior).sum()),
                   average_entropy=float(np.mean(entropies)) if entropies else None,
                   planning_seconds=sum(latencies), wall_seconds=perf_counter() - started,
                   median_latency_ms=1000 * float(np.median(latencies)) if latencies else None,
                   p95_latency_ms=1000 * float(np.quantile(latencies, .95)) if latencies else None,
                   blocked_steps=len(blocked_steps), **totals)
    return summary, rows

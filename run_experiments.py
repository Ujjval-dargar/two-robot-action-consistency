"""Run reproducible benchmarks; writes raw CSV, configuration and JSON summary.

Usage: python run_experiments.py --output results/main --seeds 30 --steps 200
"""
import argparse
import csv
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import scipy
from scipy.stats import beta, t

from mrac.algorithms import Settings, verify, exact_violation_masses, pac_budget
from mrac.model import GridModel, HistoryLedger, Observation
from mrac.simulation import POLICIES, run_episode
from mrac.spaces import EnumerationLimit


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def interval(values):
    a = np.asarray(values, dtype=float)
    mean = float(a.mean())
    half = float(t.ppf(.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a))) if len(a) > 1 else 0.
    return dict(mean=mean, ci95_low=mean-half, ci95_high=mean+half, n=len(a))


def make_frozen(seed, gap, model):
    """Shared prefix then private random walks; planner never sees the ground truth."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, gap, 271]))
    world = rng.random(model.cells) < .3
    ledger = HistoryLedger(np.full(model.cells, .5), (0, model.cells-1))
    for time in range(8 + gap):
        for r, cell in enumerate(ledger.positions):
            z = int(world[cell] if rng.random() < model.accuracy else not world[cell])
            ledger.add(Observation(time, r, cell, z))
        if time < 8:
            ledger.synchronize(model)
        ledger.positions = tuple(int(rng.choice(model.destinations(c))) for c in ledger.positions)
    return ledger


def calibration(settings, repetitions=20000, seed=4821):
    """Statistical decision-rule audit on known Bernoulli rates, one space at a time.

    These trials test the local statistical rule, not robot missions or inference.
    Each row uses fresh independent sample paths. Exact Clopper-Pearson bounds
    quantify the binomial uncertainty of an observed acceptance fraction.
    """
    rng = np.random.default_rng(seed)
    rates = [0., .005, .01, .03, .049, .05, .051, .08, .15, .30]
    rows = []
    n = pac_budget(settings.delta, settings.eta)
    bound = np.log(2 / settings.eta)
    for v in rates:
        # Same trial streams for both tests, generated independently across rows.
        samples = rng.random((repetitions, max(n, settings.sample_cap))) < v
        failures = samples[:, :n]
        has_failure = failures.any(axis=1)
        pac_stop = np.where(has_failure, failures.argmax(axis=1)+1, n)
        increments = np.where(samples[:, :settings.sample_cap],
                              np.log(settings.delta/settings.good),
                              np.log((1-settings.delta)/(1-settings.good)))
        score = increments.cumsum(axis=1)
        crossed = (score <= -bound) | (score >= bound)
        has_crossed = crossed.any(axis=1)
        stop = np.where(has_crossed, crossed.argmax(axis=1)+1, settings.sample_cap)
        final_score = score[np.arange(repetitions), stop-1]
        for method, accepts, rejects, used in [
                ("pac", ~has_failure, has_failure, pac_stop),
                ("sprt", has_crossed & (final_score <= -bound),
                 has_crossed & (final_score >= bound), stop)]:
            k = int(accepts.sum())
            low = float(beta.ppf(.025, k, repetitions-k+1)) if k else 0.
            high = float(beta.ppf(.975, k+1, repetitions-k)) if k < repetitions else 1.
            rows.append(dict(method=method, true_violation_rate=v, trials=repetitions,
                             accepts=k, rejects=int(rejects.sum()),
                             inconclusive=int((~(accepts | rejects)).sum()),
                             acceptance_rate=k/repetitions, accept_ci95_low=low,
                             accept_ci95_high=high, mean_samples_used=float(used.mean()),
                             bad_accept_bound=settings.eta/2 if v >= settings.delta else None))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="results/main")
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--steps", type=int, default=200)
    parser.add_argument("--frozen-seeds", type=int, default=10)
    parser.add_argument("--gaps", type=int, nargs="+", default=[1, 2, 4, 8, 12, 16])
    parser.add_argument("--calibration-trials", type=int, default=20000)
    parser.add_argument("--width", type=int, default=5)
    parser.add_argument("--accuracy", type=float, default=.85)
    parser.add_argument("--blackouts", type=int, default=0)
    parser.add_argument("--mission-only", action="store_true")
    args = parser.parse_args()
    if args.seeds < 1 or args.steps < 1 or args.blackouts > args.steps:
        parser.error("Invalid seed, step or blackout count")
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    model = GridModel(args.width, args.width, args.accuracy)
    settings = Settings()
    config = dict(arguments=vars(args), model=asdict(model), settings=asdict(settings),
                  python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                  platform=platform.platform(), processor=platform.processor(),
                  source_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest()
                                 for f in sorted(Path("mrac").glob("*.py"))},
                  seed_range=[0,args.seeds-1],
                  error_scope="eta=0.05 for one robot's two-space verifier invocation; not a mission risk bound",
                  protocol="exact_selective uses paper send conditions; *_sync uses explicit request plus full synchronization",
                  units="entropy in nats; wall clock in seconds; message = one-way packet")
    (out/"config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    mission = []
    for seed in range(args.seeds):
        blocked = sorted(np.random.default_rng(seed+404).choice(args.steps,args.blackouts,replace=False).tolist())
        # Rotate policy order to reduce systematic warm-up / machine-load effects.
        order = list(POLICIES[seed % len(POLICIES):] + POLICIES[:seed % len(POLICIES)])
        for policy in order:
            result, trace = run_episode(policy, seed, args.steps, model, settings, blocked,
                                        trace=(seed == 0))
            mission.append(result)
            if trace:
                write_csv(out/f"trace_{policy}_seed0.csv", trace)
        write_csv(out/"missions.csv", mission)
        print(f"missions: seed {seed+1}/{args.seeds}", flush=True)
    metrics = ["delivered_messages", "data_messages", "control_messages", "records", "disagreements",
               "planning_seconds", "median_latency_ms", "p95_latency_ms", "verifier_evaluations",
               "final_entropy", "average_entropy", "inconclusive", "conflicting_accepts"]
    summary = {p:dict(completed=sum(r["status"] == "complete" for r in mission if r["policy"] == p),
                      failed=sum(r["status"] != "complete" for r in mission if r["policy"] == p),
                      metrics={k:interval([r[k] for r in mission if r["policy"] == p and r["status"] == "complete"])
                               for k in metrics} if any(r["policy"] == p and r["status"] == "complete" for r in mission) else {})
               for p in POLICIES}
    (out/"mission_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if args.mission_only:
        return
    methods = ["exact", "exact_early", "relaxed", "simp", "pac", "sprt", "hoeffding"]
    frozen = []
    for gap in args.gaps:
        for seed in range(args.frozen_seeds):
            ledger = make_frozen(seed+800, gap, model)
            view = ledger.view(0)
            candidate = int(model.winners(view.belief(model), model.actions(view.positions))[0])
            masses = exact_violation_masses(model, view, candidate, settings)
            for method in methods:
                before = perf_counter()
                try:
                    decision = verify(model, view, method, settings, seed=seed+304, time=gap)
                    row = dict(method=method, seed=seed, gap=gap, status=decision.status,
                               elapsed_ms=1000*(perf_counter()-before), evaluations=decision.evaluations,
                               used_samples=decision.used_samples, j_evaluations=decision.j_evaluations,
                               violation0=masses[0], violation1=masses[1],
                               bad_accept=int(decision.status == "accept" and max(masses) > settings.delta), error="")
                except EnumerationLimit as exc:
                    row = dict(method=method, seed=seed, gap=gap, status="resource_limit",
                               elapsed_ms=1000*(perf_counter()-before), evaluations=None,used_samples=None,
                               j_evaluations=None,violation0=masses[0],violation1=masses[1],bad_accept=None,error=str(exc))
                frozen.append(row)
        write_csv(out/"frozen.csv", frozen)
        print(f"frozen: gap {gap} complete", flush=True)
    write_csv(out/"calibration.csv", calibration(settings,args.calibration_trials))
    print("calibration complete", flush=True)


if __name__ == "__main__":
    main()

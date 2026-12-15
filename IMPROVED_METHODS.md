# Version 2: exact reduction plus sampling when needed

The original implementations and `results/main`, `results/extra`, and
`results/blackouts` are retained. Their original core source is saved in
`archive/v1_core`; the hashes in the old configurations identify that version.
New experiments are saved separately in `results/improved`. All reference methods
are rerun alongside the improved methods; old and new CPU timings are not mixed.

## What changed

The two new policy names are `hybridpac_sync` and `hybridsprt_sync`. They share the
existing full-synchronization fallback and the following preprocessing:

1. **Remove action-irrelevant readings.** For this horizon-one information objective,
   the term `-2 H(b)` is the same for every action. Action ranking depends only on
   cells that can be visited next. Under independent cell priors, readings at other
   cells cannot change that ranking. Their probability integrates to one.
2. **Group repeated readings by count.** With a static binary cell and a constant
   binary sensor, the posterior depends on the number of positive readings, not
   their ordering. A cell visited `n` times has `n+1` possible counts, rather than
   `2**n` ordered sequences. Exact masses include the binomial multiplicity.
3. **Choose the verifier before drawing samples.** At most 64 count combinations
   per space: use exact probability bounds. Otherwise use the original PAC or
   sequential statistical rule on predictive samples. The cutoff of 64 was
   specified before the full evaluation, not selected for its test-set outcome.
4. **Reuse evaluations, not statistical weight.** Sampled histories with the same
   count vector reuse the cached winning action. Every draw still updates the
   statistical test, including duplicates. The cache is local to one fixed
   candidate/action/history invocation. It never combines different beliefs.

The sensor-count likelihood cache depends only on the model parameters, not
private observations. Its arrays are read-only. The verifiers receive only the
caller's `LocalView`, as before.

## Important change in acceptance semantics

The exact branch accepts if the true common-history violation mass is at most
`delta=0.05` in both spaces. It is **not** an exact zero-violation test, nor is it
identical to the original finite-sample candidate's acceptance probability.
This explicit change avoids rejecting a genuinely low-risk space merely because
a finite sample happened to contain a violation. Numerical comparisons use a
`1e-12` tolerance.

The sampling branch retains the original rule: Candidate 1 requires 74 passes
per space (and rejects on the first violation); Candidate 2 uses good=1%, bad=5%,
boundaries `±log(40)`, and a 500-sample cap. Cap events request synchronization.
The selection of the branch uses public history structure before sampling.
The exact branch adds no sampling error, and the sampled branch keeps its local
IID risk argument. This does not establish full decentralized agreement or a
mission-wide probability bound.

## Stronger controls

- `risk_sync`: an exact threshold comparator on the original ordered histories.
  It implements the same `violation mass <= delta` predicate as the hybrid's exact
  branch, using partial exact-mass bounds.
- `riskcount_sync`: the same predicate after relevance pruning and count grouping.
  It always uses exact inference up to the explicit resource limit. This is the
  strongest new model-specific exact reference.
- Original VERIFYAC/ENFORCEAC, relaxed/SIMP and sampled methods remain available.
  R-VERIFYAC's top-support OR high-support predicate is still a different rule.

These controls distinguish a speed gain from model reduction from a gain due to
sampling. If every mission call uses the exact branch, the two hybrids are
effectively the same exact algorithm in that experiment; they must not be reported
as demonstrating two different sampling improvements.

## Scope and limitations

The reductions rely on independent static binary cells, a homogeneous sensor,
known locations and the current one-step information objective. Correlated maps,
changing targets, history-dependent sensors, longer horizons, or a different
reward require a new sufficiency/relevance argument. This is an engineering
improvement for this model, not a generic POMDP pruning theorem or novelty claim.

Exact count enumeration can still grow exponentially in the number of relevant
cells and hit the resource limit. The hybrid then has an advantage in bounded
work, but sampling carries statistical error and can reject acceptable cases.

## Reproduce

```powershell
python -m pytest -q
python improvement_experiments.py --output results/improved --seeds 30 --steps 200 --frozen-seeds 8
python transport_experiments.py
python improvement_report.py
```

The runner saves all per-step traces, including the missing-history gaps,
exact/sampling branch counts and pruned readings. Fixed histories include natural
random walks and a clearly labelled constructed case where every missing reading
is relevant. It uses exact compressed masses to audit sampled acceptances outside
the timed section. Skipped expensive raw SIMP cases and resource limits remain
explicit in the raw data.

`evaluations` means actual belief/action-winner evaluations. `used_samples` is the
consumed stopping prefix. `sample_draws` includes the unused suffix in a computed
batch. For legacy methods the new `sample_draws` field is not instrumented; their
existing evaluation and sample counters remain the appropriate measures.

## Sending the readings with the request

The four policies ending in `_bundle` send the unshared readings in the first
packet when a robot requests synchronization. An accepting peer replies if it
has readings to share. Simultaneous initiators each transmit once. A sender with
no readings still uses a control packet. A blocked window delivers nothing.
The simulator assumes synchronized windows with either complete delivery or
a complete blackout. Asymmetric loss and acknowledgement traffic need their
own protocol. The original mission run used the exact file preserved at
`archive/simulation_before_transport.py`. The transport configuration records
the expanded simulator. The new branch leaves the earlier policies unchanged.

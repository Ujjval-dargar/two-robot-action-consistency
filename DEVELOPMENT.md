# Two-robot action consistency: implementation and sampling study

Start with the [verified comparison with the first paper](PAPER_COMPARISON.md). It separates the published numbers from the two matched simulations and tests how grouping readings affects packet counts.

This is an independent Python implementation from the supplied papers, with two
proposed sampled verifiers and reproducible comparisons. It is **not the authors'
Julia repository**, and it does **not reproduce the exact numbers in Table I**.
No public implementation link was found on the authors' project page during this
work. The maps, sensor parameters and several transport details needed to reproduce
that table were not specified in the supplied conference paper.

## Improved algorithms and results

See [the updated comparison](IMPROVEMENT_RESULTS.md) and [hybrid methods and run commands](IMPROVED_METHODS.md). The original study follows below.

## Run

From this directory, with Python 3.10 or later:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python run_experiments.py --output results/main --seeds 30 --steps 200
.\.venv\Scripts\python extra_experiments.py --output results/extra
.\.venv\Scripts\python make_report.py
```

The delivered results were run with the existing local Python environment. The
exact Python, NumPy, SciPy, platform, seeds and source hashes are recorded in
`results/main/config.json`. Timings will change on another machine. A quick run:

```powershell
python run_experiments.py --output results/quick --seeds 2 --steps 30 --frozen-seeds 2 --gaps 1 2 4 --calibration-trials 1000
```

Communication blackout sensitivity:

```powershell
python run_experiments.py --output results/blackouts --seeds 10 --steps 200 --blackouts 20 --mission-only
```

## Files

| File | Purpose |
|---|---|
| `mrac/model.py` | Occupancy map, exact Bayesian updates, joint actions, horizon-one objective, private/common histories |
| `mrac/spaces.py` | Exhaustive missing-history enumeration and predictive sampling |
| `mrac/algorithms.py` | VERIFYAC, R-VERIFYAC, R-VERIFYAC-SIMP, PAC and sequential candidates |
| `mrac/simulation.py` | Mission loop, selective ENFORCEAC and explicit full-sync comparison protocol |
| `tests/test_core.py` | Mathematical, privacy, protocol, sampler and accounting checks |
| `run_experiments.py` | Missions, fixed-history comparison and statistical calibration |
| `extra_experiments.py` | All-pass scaling stress test and repeated checks on exact small grid cases |
| `make_report.py` | Figures and readable results from saved CSVs |

## Environment and reproduction choices

The model follows the IROS paper's Section IV-A: two robots, a static binary
occupancy grid, independent cell priors, known robot positions, local noisy
observations, a cooperative negative-entropy reward and planning horizon L=1.

The main experiment uses a 5 by 5 map, four motion directions, 200 steps, a 0.5 prior
per cell and a symmetric binary sensor with 0.85 accuracy. Maps contain targets
independently with probability 0.30. Robots start at opposite corners. Moves that
leave the grid are excluded. Co-location is allowed and yields two conditionally
independent measurements of the **same** latent cell. This model measures
information gathering and joint-plan agreement; it does not encode collision
avoidance or claim a collision probability guarantee.

For L=1 the objective is J(b,a) = -2 H(b) + I(x; future observations | b,a).
We evaluate this exactly using the binary sensor entropy formula. Maximizing
information gain therefore gives the same action as maximizing J. Tests compare
this implementation with explicit enumeration of future observations, including
two robots visiting the same cell. Entropy uses natural logarithms (nats).

All algorithms use the same legal action order. Values within 1e-12 of the maximum
count as a numerical tie and the first action wins. R-VERIFYAC also resolves equal
top cumulative masses deterministically. This convention makes tied cases defined,
where the paper's strict rank separation would otherwise not terminate.

The sensor noise is indexed by episode, time, robot and cell. Policies with the
same seed see the same map and the same potential observations, even when their
paths differ. Verification randomness is separate from environment randomness.

## Original methods and source mapping

| Implementation | Source and interpretation |
|---|---|
| `verify(..., 'exact')` | IROS Section III-C, Steps 1–3. Evaluates both labelled missing-observation spaces |
| `exact_selective` | IROS Section III-D ENFORCEAC send rules. Each triggered one-way packet sends the oldest single unshared observation, then repeats |
| `verify(..., 'relaxed')` | Supplied extended excerpt Section 5.1, Eqs. (20), (26). Highest cumulative support OR support above threshold, in both spaces |
| `verify(..., 'simp')` | Extended excerpt Section 5.2, Eqs. (32)–(34). Exact partial mass lower bounds and remaining-mass upper bounds |
| `verify(..., 'exact_early')` | Decision-only exact comparator that rejects after the first witnessed violation; it does not compute all selective-send metadata |

R-VERIFYAC-SIMP processes observations in deterministic lexicographic batches,
stopping once the candidate's rank/threshold predicate is resolved. It does not
pre-enumerate and sort all sequence probabilities. Tests compare its result and
bounds with exhaustive R-VERIFYAC, including equal-mass cases. Fully enumerated
cases use the same strict-threshold convention as R-VERIFYAC, up to 1e-12 numerical
tolerance. These two decision predicates should agree for the same histories.

The code implements relaxed verifiers, but integrates them into the same full-sync
comparison protocol as the sampled candidates. It does not claim to reproduce a
separate original selective R-ENFORCEAC implementation.

## Two candidates

**Candidate 1 (`pac`)** fixes the actual candidate plan before fresh sampling.
For each of the two spaces it checks up to

    N = ceil(log(2 / eta) / delta).

A violation rejects immediately. All N passes in both spaces accept. With default
delta=0.05 and eta=0.05, N=74 per space. For one local invocation,

    P(accept AND [v_step2 > delta OR v_step3 > delta]) <= eta.

The probability is over the fresh sample draw. This is neither a posterior belief
about a parameter nor a bound on collisions, mission failure or all decisions in
a mission. The implementation deliberately reports per-invocation error budgets;
a mission-wide guarantee would require allocating a total budget over robots,
steps and retry rounds.

**Candidate 2 (`sprt`)** tests a low violation rate (<= 1%) against a high rate
(>= 5%). It permits occasional observed violations. After n samples containing k
violations, its log evidence score is

    S = k log(0.05 / 0.01) + (n-k) log(0.95 / 0.99).

Per space, accept at S <= -log(40), reject at S >= log(40), otherwise continue.
These conservative likelihood-ratio boundaries give at most 0.025 false low-rate
acceptance per space when the true rate is >= 5%, and at most 0.025 statistical
rejection per space when the true rate is <= 1%. The interval (1%, 5%) is an
indifference region. Local acceptance requires both spaces to accept. At 500
samples without a crossing, the result is **inconclusive**, which requests
communication. This fallback can communicate even for a low-rate case.

Candidate 1 already has early rejection. Candidate 2 differs through its evidence
test and tolerance of observed violations, not merely by stopping early.

Sampling draws a fresh latent map for each sequence. Repeated observations of a
cell share its latent occupancy within that sequence. After partial communication,
the sampler uses the updated common posterior, so shared observations inside the
missing window are included. These claims use the common-history predictive
distribution, which generally differs from conditioning on a robot's private data.

Samples are evaluated in batches of 16. `used_samples` counts the stopping prefix;
`verifier_evaluations` counts **all computed samples**, including unused samples in
the last batch. RNG prefixes are invariant to batching. Corresponding spaces use
the same random stream on both robots. Shared randomness alone is not a proof of
joint agreement for the sequential candidate; executed disagreement is measured.

## Communication policies and fair comparisons

| Policy | Communication behavior |
|---|---|
| `always` | Two one-way data packets at every step with available communication |
| `never` | No messages |
| `exact_selective` | Original send conditions, one oldest observation per triggered packet, repeat until verified |
| `exact_sync` | Exact verification plus explicit synchronization fallback |
| `relaxed_sync`, `simp_sync` | Extended local verifiers plus the same fallback |
| `pac_sync`, `sprt_sync` | Our local candidates plus the same fallback |

For every `*_sync` policy, each rejecting/inconclusive robot sends a one-way control
request. A successful request triggers full sharing of unsent data, at most one
data packet per direction, followed by recomputing the preferred plan. If both
robots accept, they execute after an agreed communication window. Reliable delivery
and synchronized rounds are assumed. The simulator compares local choices for
evaluation only; it does not silently force synchronization when choices disagree.

Count data packets, control packets, and observation records separately. A packet
containing 20 observations is one message but 20 records. No bandwidth/byte claim
is made. Paper packet counts cannot be compared directly with a different batching
policy. The main selective baseline intentionally transmits one record per packet.

During blackouts, no message is delivered and each robot executes its current local
choice. This explicit fallback can disagree; a reliable-communication theorem does
not apply during those steps. Attempted messages are logged separately.

## Experiments and interpretation

1. **Closed-loop missions:** 30 paired seeds, 200 steps, all eight policies. Report
   seed-level means and Student-t 95% confidence intervals, not correlated time-step
   confidence intervals. Final and average entropy come from an evaluation-only
   observer with all actual observations. Its belief is never available to agents.
2. **Fixed histories:** one robot, identical histories and candidate action for
   every method, gaps 1, 2, 4, 8, 12, 16. Include early-reject exact checking to avoid
   comparing sampling only with an unnecessarily exhaustive rejection path.
3. **Stable-history stress test:** deliberately place missing observations at a
   cell outside every one-step action destination. This gives an all-pass case to
   illustrate enumeration growth. A specialized relevance-pruning exact algorithm
   could avoid this enumeration. This is not evidence of typical mission speedup.
4. **Statistical calibration:** known Bernoulli violation rates with 20,000 fresh
   runs per rate and candidate. Report acceptance, rejection, cap events and exact
   Clopper-Pearson confidence intervals. These are local rule tests, not missions.
5. **Actual grid certificate audit:** exact violation masses on 15 small frozen
   cases, with 200 fresh runs per candidate per case.
6. **Blackouts:** 10 paired seeds with 20 randomly blocked planning instants.

The fixed-history `hoeffding` method is a controlled comparator: it estimates the
same violation probability with an upper Hoeffding bound, using independent
predictive sequences. It does not implement all of the full paper's continuous
belief or nested estimator machinery.

The public extended paper's Section 6.2 already estimates action support from
sampled observations and mentions Hoeffding bounds. Consequently, sampling by
itself is not a new contribution. This project evaluates specific stopping and
certificate rules; algorithmic novelty and a full decentralized protocol theorem
remain open research questions.

Exact enumeration has an explicit 65,536-sequence per-space limit. A mission that
hits it is labelled `resource_limit`, retained in raw results and excluded from
completed-episode averages with its failure count shown. No automatic speedup or
hidden synchronization replaces failed exact enumeration.

## Sources

- Supplied `../Material/Kundu2024iros (1).pdf`, IROS 2024, Sections II–IV.
- Supplied `../Material/mrac-extended (1).pdf`, printed pages 10–14, Sections 5–6.1.
- [Authors' project page](https://anpl-technion.github.io/research/research-MRBSPinconsistentHistories/).
- [Complete extended paper, arXiv v2](https://arxiv.org/html/2403.05962v2), including Section 6.2. Its version/numbering differs from the supplied excerpt.
- [Berkeley notes on Bernoulli sequential likelihood-ratio tests](https://ucb-stat-159-s21.github.io/site/Notes/sprt.html). The implementation uses conservative reciprocal boundaries, not approximate Wald thresholds.

The accompanying PowerPoint reports implementation choices and measured results.
Examples and measured results are labelled separately.

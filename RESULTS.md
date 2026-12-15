# Implementation and measured results

Independent Python reconstruction of the supplied algorithms. These are new simulation results, not a reproduction of the paper’s Table I.

## Main experiment

30 paired seeds × 200 steps × 8 policies = 48,000 robot-team planning steps. All 240 episodes completed. The model uses a 5 × 5 grid, four moves, maximum-entropy priors and sensor accuracy 0.85.

| Policy | Messages (mean ± 95% CI half-width) | Disagreements / 200 | Planning seconds | Mean map entropy (nats) |
|---|---:|---:|---:|---:|
| Always communicate | 400.00 ± 0.00 | 0.00 | 0.053 | 2.069 |
| Never communicate | 0.00 ± 0.00 | 169.13 | 0.641 | 2.432 |
| Exact selective | 396.20 ± 0.86 | 0.00 | 0.617 | 2.043 |
| Exact + sync | 370.00 ± 3.65 | 0.00 | 0.285 | 2.046 |
| Relaxed + sync | 314.37 ± 7.59 | 0.00 | 0.505 | 2.055 |
| SIMP + sync | 314.37 ± 7.59 | 0.00 | 0.318 | 2.055 |
| Candidate 1 + sync | 370.00 ± 3.65 | 0.00 | 0.841 | 2.046 |
| Candidate 2 + sync | 370.00 ± 3.65 | 0.00 | 0.981 | 2.046 |

Messages include control requests and data packets. Exact selective sends one oldest observation per triggered packet. The other verifier policies use the same full-sync fallback. These protocol differences matter when comparing message totals.

Candidate 1 and Candidate 2 had the same communication and entropy outcomes as exact + sync on this suite, but higher runtime. R-VERIFYAC-SIMP matched the relaxed predicate and used fewer messages than the sampled candidates. Zero observed disagreements is an empirical outcome, not a proof of zero mission risk.

## Fixed histories

One local verifier, 10 cases per gap. The early-reject exact comparator is included so sampling is not compared only with exhaustive rejection. Timings are medians and may hide difficult-case tails; raw CSVs also support mean and tail analysis.

| Method | Gap 1 (ms) | Gap 4 (ms) | Gap 16 (ms) |
|---|---:|---:|---:|
| Exact exhaustive | 0.530 | 0.991 | 1674.133 |
| Exact early reject | 0.316 | 0.466 | 0.925 |
| R-VERIFYAC | 0.501 | 0.516 | 860.208 |
| R-VERIFYAC-SIMP | 0.445 | 0.526 | 492.739 |
| Candidate 1 | 0.754 | 0.645 | 1.018 |
| Candidate 2 | 0.793 | 0.542 | 0.973 |
| Hoeffding comparator | 28.906 | 25.191 | 31.752 |

The constructed stable-history suite isolates all-pass enumeration. Its missing observations concern a cell outside the next-step action destinations. Sampling has a fixed/statistical cost there, but a relevance-pruning exact method could avoid enumeration altogether. Do not generalize this stress-test speedup to all robot missions.

## Candidate 2 changes acceptance, not just stopping time

| True violation rate | Candidate | Acceptance (%) | Mean samples used | Inconclusive (%) |
|---|---|---:|---:|---:|
| 0% | Candidate 1 | 100.000 | 74.00 | 0.000 |
| 0% | Candidate 2 | 100.000 | 90.00 | 0.000 |
| 1% | Candidate 1 | 47.570 | 52.60 | 0.000 |
| 1% | Candidate 2 | 98.205 | 144.70 | 0.240 |
| 5% | Candidate 1 | 2.355 | 19.67 | 0.000 |
| 5% | Candidate 2 | 2.635 | 100.32 | 0.180 |

At a 1% true violation rate, Candidate 2 accepts much more often but consumes more samples. At a 5% rate, the observed sequential acceptance fraction is 2.635%, with a 95% binomial interval of 2.417%–2.866%. That interval includes the 2.5% theoretical upper bound. Exact dynamic programming gives 2.4047% acceptance for this capped rule, below 2.5%. A finite Monte Carlo estimate can exceed the bound because of sampling variability.

The statistical tests concern one observation space. The two-space verifier uses a union bound. Repeated mission decisions require a separate total error budget.

The actual-grid audit ran 6,000 local verifications on 15 fixed cases and recorded 0 bad certificates. This finite audit does not establish a universal risk guarantee.

## Communication blackout sensitivity

10 paired seeds, 200 steps, 20 blocked planning instants per episode. During a blackout robots execute their local choices.

| Policy | Delivered messages | Disagreements / 200 |
|---|---:|---:|
| Always communicate | 360.00 | 1.10 |
| Never communicate | 0.00 | 169.60 |
| Exact selective | 396.90 | 12.10 |
| Exact + sync | 351.60 | 6.70 |
| Relaxed + sync | 293.60 | 7.60 |
| SIMP + sync | 293.60 | 7.60 |
| Candidate 1 + sync | 351.60 | 6.70 |
| Candidate 2 + sync | 351.20 | 6.70 |

## What this establishes

- Working original and extended local verifiers, the original selective communication rules, two sampled candidates, and explicit comparison protocols.
- Exact small-case tests check inference, sampled-sequence distributions, deterministic bounds and communication progress.
- Candidate 2 trades additional sampling for fewer statistical rejections in low-but-nonzero violation cases.
- These small missions do not show an end-to-end benefit for the sampled candidates. Larger gaps and realistic communication costs are appropriate next experiments.
- Complete-paper Section 6.2 already uses sampling and Hoeffding bounds. Novelty and full decentralized guarantees are not established here.

## Reproduce and inspect

See [README.md](README.md) for commands, source mapping and assumptions. Raw outputs are in `results/main`, `results/extra` and `results/blackouts`. Figures are in `figures` as PNG and PDF. `results/presentation_data.json` supplies every measured value used in the presentation.

# VERIFYAC and ENFORCEAC comparison

The first presentation uses two rows of Table I in the IROS paper. The reliable case uses four moves. The restricted case uses eight moves and 20 blocked instants. Both use a 0.5 prior and 200 planning steps. The earlier four-move blackout run is a different experiment.

## Published results

| Setting | Always share | Never share | ENFORCEAC |
|---|---|---|---|
| Four moves, reliable | 400 / 0 | 0 / 181 | 238 / 0 |
| Eight moves, blocked | 360 / 14 | 0 / 194 | 224 / 13 |

Each entry gives one-way communications / inconsistent planning steps. Source: Kundu et al., IROS 2024, Table I and IP_presentation.pdf, slide 19. The authors’ exact maps, noise realizations and packet grouping are unavailable. Our implementation uses a 5 × 5 grid, 0.85 sensor accuracy and 0.30 target density. Compare methods within each simulation setting.

## 4 moves, 0 blocked steps

Mean per 200-step mission across seeds 0–9.

| Method | Packets | Reading records | Disagreements | Planning seconds | Mean entropy | Hybrid sampled checks |
|---|---:|---:|---:|---:|---:|---:|
| always | 400.000 | 400.000 | 0.000 | 0.040 | 2.030 | 0.000 |
| never | 0.000 | 0.000 | 169.600 | 0.490 | 2.379 | 0.000 |
| exact_selective | 396.000 | 396.000 | 0.000 | 0.457 | 1.966 | 0.000 |
| exact_all | 175.100 | 399.300 | 0.000 | 0.294 | 1.977 | 0.000 |
| exact_bundle | 186.600 | 399.200 | 0.000 | 0.222 | 1.978 | 0.000 |
| hybridpac_bundle | 186.600 | 399.200 | 0.000 | 0.199 | 1.978 | 0.000 |
| hybridsprt_bundle | 186.600 | 399.200 | 0.000 | 0.195 | 1.978 | 0.000 |

hybridpac_bundle differed from exact verification with the same exchange on 0 of 2,000 steps when comparing joint choices, records and data packets.

hybridsprt_bundle differed from exact verification with the same exchange on 0 of 2,000 steps when comparing joint choices, records and data packets.

## 8 moves, 20 blocked steps

Mean per 200-step mission across seeds 0–9.

| Method | Packets | Reading records | Disagreements | Planning seconds | Mean entropy | Hybrid sampled checks |
|---|---:|---:|---:|---:|---:|---:|
| always | 360.000 | 400.000 | 4.700 | 0.046 | 1.985 | 0.000 |
| never | 0.000 | 0.000 | 178.800 | 0.497 | 2.283 | 0.000 |
| exact_selective | 398.200 | 398.200 | 11.700 | 0.454 | 2.062 | 0.000 |
| exact_all | 189.100 | 398.900 | 9.800 | 0.321 | 2.079 | 0.000 |
| exact_bundle | 208.600 | 399.400 | 9.600 | 0.230 | 2.042 | 0.000 |
| hybridpac_bundle | 208.600 | 399.400 | 9.600 | 0.189 | 2.042 | 0.000 |
| hybridsprt_bundle | 208.600 | 399.400 | 9.600 | 0.193 | 2.042 | 0.000 |

hybridpac_bundle differed from exact verification with the same exchange on 0 of 2,000 steps when comparing joint choices, records and data packets.

hybridsprt_bundle differed from exact verification with the same exchange on 0 of 2,000 steps when comparing joint choices, records and data packets.

## How to read the comparison

VERIFYAC checks whether every possible missing history supports the local joint plan. ENFORCEAC decides who sends information and repeats the check. exact_selective sends one oldest reading per triggered sender. exact_all uses the same sender conditions and sends all pending readings from that sender. exact_bundle uses VERIFYAC with the candidates’ full synchronization rule. The hybrids accept exact violation probability up to 5% for at most 64 groups and otherwise use PAC or SPRT. A packet can carry several readings. Lower packet counts alone cannot establish a saving in bytes.


## Verification time

Median milliseconds per local check on eight paired histories per length. Full VERIFYAC also collects information to select senders. Early exact stops when the decision is known.

| Missing readings per robot | Full VERIFYAC | Early exact | Hybrid PAC | Hybrid SPRT |
|---|---:|---:|---:|---:|
| 4 | 1.028 | 0.636 | 0.427 | 0.475 |
| 8 | 4.216 | 0.419 | 0.465 | 0.408 |
| 12 | 72.724 | 0.530 | 0.601 | 0.625 |
| 16 | 1357.680 | 0.602 | 0.658 | 0.752 |

Both candidates stayed in the exact branch for all mission checks. Neither demonstrated a saving from sampling. The earlier reliable result of about 185 packets used 30 seeds. This comparison uses ten paired seeds and gives 186.6. Comparing either with the published 238 cannot isolate an algorithm effect.

To repeat the study, run `python paper_check.py`, `python verify_check.py` and `python audit_paper.py` from the project directory. Raw per-step traces and hashes are in `results/paper_check`.
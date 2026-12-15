# Can sampling reduce communication?

With reliable links, the revised candidates averaged 142.6 packets, down from 184.2 for the previous hybrids and 172.4 for bundled ENFORCEAC. All three approaches had zero disagreements. Scattered outages increased disagreements for the revised candidates. The unsampled version was close in packet count and faster.

## How the new rule works

Both robots independently predict the same reference plan from shared information. Each robot sends all pending readings only if its own preferred plan differs from that reference. They repeat after delivery. When nobody sends on a working link, both local plans match the reference. During an outage, each robot uses its own plan. This assumes synchronous rounds, shared random seeds, known positions and reliable detection of silence when communication works. It checks agreement on the actual step. It does not certify every possible missing history as VERIFYAC does.

The unsampled control uses the plan based on shared readings. The sampled versions draw eight hypothetical histories per robot and propose the most frequent plan. If that differs from the shared plan, they test it on fresh draws from both histories. PAC requires 74 passes per history. SPRT tests 1% against 5% violation probability with a 500-draw cap. If either check fails or is inconclusive they use the shared plan. The optimized versions skip sampling if either history cannot affect any destination.

Each run has 200 steps on a 5 × 5 grid. Reliable links use four moves. Both outage conditions use eight moves. Scattered outages block 20 random steps. Two bursts block steps 40–49 and 120–129, counting from zero. Comparisons use matched maps, sensor noise and outages within each setting. ENFORCEAC is our independent implementation using all pending readings per selected sender.

## Additional maps, seeds 10–29

### Reliable link

| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 172.400 | 0.000 | 397.850 | 0.000 | 0.421 | 2.084 |
| Previous hybrid PAC | 184.200 | 0.000 | 398.900 | 0.000 | 0.268 | 2.080 |
| Previous hybrid SPRT | 184.200 | 0.000 | 398.900 | 0.000 | 0.272 | 2.080 |
| Reference without sampling | 142.900 | 0.000 | 396.250 | 0.000 | 0.165 | 2.098 |
| Revised PAC | 142.600 | 0.000 | 396.300 | 4643.000 | 0.350 | 2.086 |
| Revised SPRT | 142.600 | 0.000 | 396.300 | 5352.400 | 0.366 | 2.086 |

PAC and SPRT differed on 0 of 4,000 steps in their joint choices, packet counts or reading counts.

- Previous hybrid PAC minus revised PAC averaged 41.60 packets. The paired 95% t interval was [37.54, 45.66].
- Bundled ENFORCEAC minus revised PAC averaged 29.80 packets. The paired 95% t interval was [26.36, 33.24].
- Reference without sampling minus revised PAC averaged 0.30 packets. The paired 95% t interval was [-0.27, 0.87].

### Scattered outages

| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 191.900 | 8.050 | 398.200 | 0.000 | 0.438 | 2.049 |
| Previous hybrid PAC | 211.600 | 8.450 | 398.600 | 0.000 | 0.274 | 2.045 |
| Previous hybrid SPRT | 211.600 | 8.450 | 398.600 | 0.000 | 0.274 | 2.045 |
| Reference without sampling | 152.200 | 12.750 | 397.800 | 0.000 | 0.170 | 2.035 |
| Revised PAC | 151.250 | 12.700 | 398.150 | 5892.000 | 0.406 | 2.029 |
| Revised SPRT | 151.250 | 12.700 | 398.150 | 6446.400 | 0.424 | 2.029 |

PAC and SPRT differed on 0 of 4,000 steps in their joint choices, packet counts or reading counts.

- Previous hybrid PAC minus revised PAC averaged 60.35 packets. The paired 95% t interval was [53.52, 67.18].
- Bundled ENFORCEAC minus revised PAC averaged 40.65 packets. The paired 95% t interval was [35.29, 46.01].
- Reference without sampling minus revised PAC averaged 0.95 packets. The paired 95% t interval was [-0.93, 2.83].

### Two long outages

| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 181.350 | 15.600 | 397.600 | 0.000 | 1.211 | 2.026 |
| Previous hybrid PAC | 201.300 | 15.750 | 398.100 | 67.200 | 0.286 | 2.026 |
| Previous hybrid SPRT | 201.300 | 15.750 | 398.100 | 67.200 | 0.282 | 2.026 |
| Reference without sampling | 147.250 | 15.750 | 397.050 | 0.000 | 0.179 | 2.030 |
| Revised PAC | 148.100 | 15.950 | 397.050 | 5919.600 | 0.428 | 2.027 |
| Revised SPRT | 148.100 | 15.950 | 397.050 | 6440.000 | 0.429 | 2.027 |

PAC and SPRT differed on 0 of 4,000 steps in their joint choices, packet counts or reading counts.

- Previous hybrid PAC minus revised PAC averaged 53.20 packets. The paired 95% t interval was [46.84, 59.56].
- Bundled ENFORCEAC minus revised PAC averaged 33.25 packets. The paired 95% t interval was [28.34, 38.16].
- Reference without sampling minus revised PAC averaged -0.85 packets. The paired 95% t interval was [-2.18, 0.48].

## Initial experiments, seeds 0–9

### Reliable link

| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 175.100 | 0.000 | 399.300 | 0.000 | 0.405 | 1.977 |
| VERIFYAC + full exchange | 186.600 | 0.000 | 399.200 | 0.000 | 0.303 | 1.978 |
| Previous hybrid PAC | 186.600 | 0.000 | 399.200 | 0.000 | 0.265 | 1.978 |
| Previous hybrid SPRT | 186.600 | 0.000 | 399.200 | 0.000 | 0.268 | 1.978 |
| Reference without sampling | 143.000 | 0.000 | 396.400 | 0.000 | 0.151 | 2.032 |
| Pilot reference PAC | 142.900 | 0.000 | 395.800 | 8217.200 | 0.458 | 1.976 |
| Pilot reference SPRT | 142.900 | 0.000 | 395.800 | 8924.800 | 0.467 | 1.976 |
| Pure PAC | 186.600 | 0.000 | 399.200 | 35210.400 | 0.822 | 1.978 |
| Pure SPRT | 186.600 | 0.000 | 399.200 | 45280.000 | 0.993 | 1.978 |
| PAC cutoff 4 | 186.600 | 0.000 | 399.200 | 0.000 | 0.262 | 1.978 |
| SPRT cutoff 4 | 186.600 | 0.000 | 399.200 | 0.000 | 0.266 | 1.978 |

### Scattered outages

| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 189.100 | 9.800 | 398.900 | 0.000 | 0.426 | 2.079 |
| VERIFYAC + full exchange | 208.600 | 9.600 | 399.400 | 0.000 | 0.315 | 2.042 |
| Previous hybrid PAC | 208.600 | 9.600 | 399.400 | 0.000 | 0.274 | 2.042 |
| Previous hybrid SPRT | 208.600 | 9.600 | 399.400 | 0.000 | 0.266 | 2.042 |
| Reference without sampling | 155.900 | 10.200 | 397.400 | 0.000 | 0.166 | 2.072 |
| Pilot reference PAC | 156.300 | 10.600 | 398.400 | 8439.600 | 0.496 | 2.080 |
| Pilot reference SPRT | 156.300 | 10.600 | 398.400 | 9043.200 | 0.486 | 2.080 |
| Pure PAC | 208.600 | 9.600 | 399.400 | 29365.200 | 0.740 | 2.042 |
| Pure SPRT | 208.600 | 9.600 | 399.400 | 37436.800 | 0.861 | 2.042 |
| PAC cutoff 4 | 208.600 | 9.600 | 399.400 | 143.600 | 0.274 | 2.042 |
| SPRT cutoff 4 | 208.600 | 9.600 | 399.400 | 156.800 | 0.283 | 2.042 |

### Two long outages

| Method | Packets | Disagreements | Readings | Draws | Planning seconds | Mean entropy |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 182.300 | 15.800 | 398.600 | 0.000 | 1.207 | 2.008 |
| VERIFYAC + full exchange | 195.000 | 15.900 | 398.600 | 0.000 | 0.896 | 1.974 |
| Previous hybrid PAC | 195.000 | 15.900 | 398.600 | 49.600 | 0.287 | 1.974 |
| Previous hybrid SPRT | 195.000 | 15.900 | 398.600 | 49.600 | 0.283 | 1.974 |
| Reference without sampling | 145.700 | 15.100 | 397.900 | 0.000 | 0.175 | 1.993 |
| Pilot reference PAC | 142.900 | 15.500 | 397.300 | 8596.800 | 0.480 | 2.001 |
| Pilot reference SPRT | 142.900 | 15.500 | 397.300 | 9145.600 | 0.476 | 2.001 |
| Pure PAC | 195.000 | 15.900 | 398.600 | 29103.800 | 0.741 | 1.974 |
| Pure SPRT | 195.000 | 15.900 | 398.600 | 37131.200 | 0.866 | 1.974 |
| PAC cutoff 4 | 195.000 | 15.900 | 398.600 | 540.200 | 0.271 | 1.974 |
| SPRT cutoff 4 | 195.000 | 15.900 | 398.600 | 566.400 | 0.279 | 1.974 |

## Interpretation

The change in who sends explains most of the packet reduction. Sampling alone gave no clear additional packet benefit. The original pure methods used different numbers of draws and still produced the same mean packet counts. The 4-group threshold increased sampling during outages. Counts include delivered one-way packets, excluding network overhead. Similar reading counts mean smaller packet counts do not establish equivalent byte savings. Draws include both robots, pilot samples and vectorized batches. Planning times are approximate wall-clock measurements with five parallel workers. Lower entropy means less remaining uncertainty. The additional seeds were separate from this pilot, not a new external dataset. Intervals describe variability over paired maps.

## Reproduce from mrac_sim

~~~
python sampling_trial.py main pac sprt pac4 sprt4 exact_all exact_bundle hybridpac_bundle hybridsprt_bundle
python sampling_trial.py reference refbase refpac refsprt
python sampling_trial.py holdout reffastpac reffastsprt refbase exact_all hybridpac_bundle hybridsprt_bundle
python audit_sampling.py
~~~
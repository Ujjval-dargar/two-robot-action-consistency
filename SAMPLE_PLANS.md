# Two sampling-based communication algorithms

Both robots use the same map probabilities, public visit locations and shared random seed. A sample is a pair of simulated observation histories from one hypothetical map. Neither robot reads the other’s private observations. Histories that cannot affect the next move are skipped.

## Candidate 1 • Sample vote

Draw 32 pairs. For each pair, give each plan one vote per robot that considers it optimal, including ties. Choose the plan with the most votes.

## Candidate 2 • Packet cost

Estimate how many one-way packets each possible reference plan would require. If both accept, zero packets are needed. If both reject, two are sent. When only one rejects, simulate whether the other will need to reply. Choose the lowest estimated cost. Start at eight pairs, extend to 32 and then 64 unless the best plan has zero observed cost or leads by at least one packet per pair on average. The stopping rule is a heuristic.

## Execution

Each robot checks the proposed plan against its actual local information gain. If equally optimal within 1e-12, it uses that plan. Otherwise it sends all pending readings. After delivery the robots recheck against the updated shared plan. The protocol assumes synchronous rounds and a shared seed. During a blackout each uses a local optimum. On a working link the check enforces current agreement. It provides no VERIFYAC certificate covering all possible histories.

## What changed

These replace the earlier PAC and SPRT tests. To isolate sampling budget, compare the same voting algorithm with one and 32 paired draws. To separate tie handling, compare previous PAC with and without acceptance of equally good plans. Each row averages 20 matched missions of 200 steps, seeds 30–49. Lower entropy means less map uncertainty. Seconds are local planning time measured with six workers. Draw counts include both robots generating the same pairs. Packets can carry many readings. Smaller packet counts need not imply proportional byte savings.

## 4 moves, 0 blocked steps, uniform prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 172.900 | 0.000 | 398.400 | 2.040 | 0.414 | 0.000 |
| Previous PAC | 141.850 | 0.000 | 397.300 | 2.048 | 0.345 | 4723.800 |
| Previous PAC with ties | 114.100 | 0.000 | 395.800 | 1.992 | 0.364 | 5214.000 |
| Vote with one draw | 93.150 | 0.000 | 394.300 | 2.011 | 0.311 | 344.800 |
| Sample vote | 79.400 | 0.000 | 393.400 | 2.049 | 0.483 | 11459.200 |
| Packet cost | 77.400 | 0.000 | 391.050 | 2.035 | 0.938 | 14352.000 |

The two candidates differed on joint plan choices or packet counts on 3015 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 13.75 packets. Paired 95% t interval [9.34, 18.16].
- Previous PAC with ties minus Sample vote averaged 34.70 packets. Paired 95% t interval [30.98, 38.42].
- Previous PAC with ties minus Packet cost averaged 36.70 packets. Paired 95% t interval [33.47, 39.93].
- Sample vote minus Packet cost averaged 2.00 packets. Paired 95% t interval [-1.73, 5.73].

## 4 moves, 0 blocked steps, informative prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 176.250 | 0.000 | 398.400 | 1.478 | 0.409 | 0.000 |
| Previous PAC | 141.700 | 0.000 | 398.100 | 1.479 | 0.338 | 4562.600 |
| Previous PAC with ties | 118.450 | 0.000 | 396.500 | 1.437 | 0.370 | 5239.400 |
| Vote with one draw | 92.800 | 0.000 | 393.350 | 1.455 | 0.307 | 345.000 |
| Sample vote | 80.100 | 0.000 | 389.450 | 1.462 | 0.480 | 11312.000 |
| Packet cost | 78.800 | 0.000 | 390.050 | 1.445 | 0.942 | 14204.800 |

The two candidates differed on joint plan choices or packet counts on 3062 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 12.70 packets. Paired 95% t interval [7.87, 17.53].
- Previous PAC with ties minus Sample vote averaged 38.35 packets. Paired 95% t interval [33.47, 43.23].
- Previous PAC with ties minus Packet cost averaged 39.65 packets. Paired 95% t interval [35.50, 43.80].
- Sample vote minus Packet cost averaged 1.30 packets. Paired 95% t interval [-1.43, 4.03].

## 8 moves, 0 blocked steps, uniform prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 203.100 | 0.000 | 398.850 | 1.948 | 0.436 | 0.000 |
| Previous PAC | 164.150 | 0.000 | 397.750 | 1.949 | 0.398 | 5670.600 |
| Previous PAC with ties | 133.700 | 0.000 | 397.300 | 1.946 | 0.420 | 6598.200 |
| Vote with one draw | 100.550 | 0.000 | 393.250 | 1.966 | 0.330 | 357.500 |
| Sample vote | 85.400 | 0.000 | 392.900 | 1.949 | 0.523 | 11811.200 |
| Packet cost | 82.550 | 0.000 | 389.050 | 1.939 | 1.131 | 17256.800 |

The two candidates differed on joint plan choices or packet counts on 2974 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 15.15 packets. Paired 95% t interval [10.92, 19.38].
- Previous PAC with ties minus Sample vote averaged 48.30 packets. Paired 95% t interval [43.63, 52.97].
- Previous PAC with ties minus Packet cost averaged 51.15 packets. Paired 95% t interval [47.29, 55.01].
- Sample vote minus Packet cost averaged 2.85 packets. Paired 95% t interval [-0.96, 6.66].

## 8 moves, 0 blocked steps, informative prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 206.000 | 0.000 | 398.000 | 1.419 | 0.438 | 0.000 |
| Previous PAC | 162.600 | 0.000 | 397.350 | 1.414 | 0.381 | 5463.200 |
| Previous PAC with ties | 132.450 | 0.000 | 397.350 | 1.423 | 0.407 | 6189.600 |
| Vote with one draw | 103.950 | 0.000 | 395.750 | 1.420 | 0.335 | 358.300 |
| Sample vote | 87.000 | 0.000 | 392.750 | 1.454 | 0.515 | 11734.400 |
| Packet cost | 85.450 | 0.000 | 392.400 | 1.434 | 1.120 | 17079.200 |

The two candidates differed on joint plan choices or packet counts on 3150 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 16.95 packets. Paired 95% t interval [12.18, 21.72].
- Previous PAC with ties minus Sample vote averaged 45.45 packets. Paired 95% t interval [41.06, 49.84].
- Previous PAC with ties minus Packet cost averaged 47.00 packets. Paired 95% t interval [42.07, 51.93].
- Sample vote minus Packet cost averaged 1.55 packets. Paired 95% t interval [-2.77, 5.87].

## 8 moves, 20 blocked steps, uniform prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 190.350 | 9.300 | 398.450 | 1.962 | 0.430 | 0.000 |
| Previous PAC | 153.100 | 10.950 | 398.300 | 1.960 | 0.384 | 5835.400 |
| Previous PAC with ties | 124.650 | 9.600 | 396.000 | 1.918 | 0.422 | 6604.600 |
| Vote with one draw | 96.200 | 7.000 | 393.450 | 1.988 | 0.328 | 359.400 |
| Sample vote | 81.650 | 6.150 | 389.800 | 1.986 | 0.507 | 11849.600 |
| Packet cost | 78.100 | 5.900 | 392.650 | 1.958 | 1.181 | 17621.600 |

The two candidates differed on joint plan choices or packet counts on 3040 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 14.55 packets. Paired 95% t interval [10.50, 18.60].
- Previous PAC with ties minus Sample vote averaged 43.00 packets. Paired 95% t interval [39.05, 46.95].
- Previous PAC with ties minus Packet cost averaged 46.55 packets. Paired 95% t interval [42.26, 50.84].
- Sample vote minus Packet cost averaged 3.55 packets. Paired 95% t interval [0.93, 6.17].

## 8 moves, 20 blocked steps, informative prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 193.000 | 9.750 | 398.300 | 1.444 | 0.430 | 0.000 |
| Previous PAC | 154.400 | 10.550 | 398.150 | 1.397 | 0.405 | 5906.800 |
| Previous PAC with ties | 123.950 | 9.950 | 394.500 | 1.403 | 0.421 | 6561.800 |
| Vote with one draw | 99.950 | 8.400 | 394.600 | 1.426 | 0.328 | 357.300 |
| Sample vote | 81.150 | 5.950 | 390.700 | 1.441 | 0.513 | 11696.000 |
| Packet cost | 81.450 | 6.250 | 393.150 | 1.440 | 1.178 | 17696.000 |

The two candidates differed on joint plan choices or packet counts on 3127 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 18.80 packets. Paired 95% t interval [14.14, 23.46].
- Previous PAC with ties minus Sample vote averaged 42.80 packets. Paired 95% t interval [39.03, 46.57].
- Previous PAC with ties minus Packet cost averaged 42.50 packets. Paired 95% t interval [38.56, 46.44].
- Sample vote minus Packet cost averaged -0.30 packets. Paired 95% t interval [-4.08, 3.48].

## 8 moves, 30 blocked steps, uniform prior

| Algorithm | Packets | Not-AC | Readings | Entropy | Seconds | Draws |
|---|---:|---:|---:|---:|---:|---:|
| Bundled ENFORCEAC | 184.650 | 13.550 | 397.850 | 1.981 | 0.419 | 0.000 |
| Previous PAC | 145.150 | 16.800 | 397.200 | 1.977 | 0.408 | 6107.000 |
| Previous PAC with ties | 116.400 | 14.700 | 396.150 | 1.969 | 0.429 | 6892.800 |
| Vote with one draw | 93.300 | 11.050 | 392.650 | 1.987 | 0.330 | 358.200 |
| Sample vote | 77.200 | 9.200 | 391.050 | 2.006 | 0.515 | 11808.000 |
| Packet cost | 76.150 | 9.800 | 390.500 | 1.981 | 1.183 | 17796.800 |

The two candidates differed on joint plan choices or packet counts on 3224 of 4,000 steps. Their trajectories can diverge.

- Vote with one draw minus Sample vote averaged 16.10 packets. Paired 95% t interval [12.61, 19.59].
- Previous PAC with ties minus Sample vote averaged 39.20 packets. Paired 95% t interval [35.68, 42.72].
- Previous PAC with ties minus Packet cost averaged 40.25 packets. Paired 95% t interval [36.18, 44.32].
- Sample vote minus Packet cost averaged 1.05 packets. Paired 95% t interval [-2.33, 4.43].

## Reproduction

The 5 × 5 grid uses a 0.85 sensor, a 0.30 occupancy rate and horizon one. Informative priors are set to 0.7 for occupied cells and 0.3 elsewhere. Uniform priors use 0.5. These are independent simulations. The paper’s original maps and timings are separate. The intervals are descriptive, with no multiple comparison correction.

~~~
python sample_plans.py main never always exact_all reffastpac pactie vote cost vote1
python audit_sample_plans.py
python render_sample_plans.py
~~~
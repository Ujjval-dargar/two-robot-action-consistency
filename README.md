# Two-robot action consistency

How often can two robots agree on their next move without exchanging sensor readings? [main.py](main.py) tests two sampling algorithms on a 5 × 5 search grid.

- [Sample Vote](main.py#L279) picks the plan with the most votes from simulated robots.
- [Packet Cost](main.py#L285) picks the plan expected to need the fewest messages.

Both are compared with ENFORCEAC using VERIFYAC, always sharing when possible, never sharing, and a single-sample version of Sample Vote.

## Quick start

With Python 3.11 or newer, run all six methods on one map (case A).

~~~sh
python -m pip install "numpy>=2.0,<3" "scipy>=1.13,<2"
python main.py
~~~

## Reproduce the report

Run 7 settings × 20 maps × 6 methods for 840 missions of 200 steps each.

~~~sh
python main.py --case all --seeds 20 --workers 6 --outdir results
~~~

Each run overwrites `results/missions.csv` (individual missions) and `results/summary.json` (averages). **Not-AC** counts steps when the robots disagree. **COMM** counts delivered packets.

# Two-robot action consistency

Two robots search a 5 × 5 grid with noisy sensors and occasional communication outages. The simulator compares two sampling methods with always sharing, never sharing, and an independent implementation of VERIFYAC and ENFORCEAC.

- **Sample Vote** simulates 32 pairs of private observation histories and proposes a joint move with the most support.
- **Packet Cost** uses 8, 32 or 64 pairs to estimate how many packets each proposal would require, including a possible reply.

Both robots check the proposal against their actual local information. This tests current agreement under synchronized communication. It does not provide the exhaustive guarantee of VERIFYAC.

## Getting started

Use Python 3.11 or newer in a virtual environment. The recorded repeat run used Python 3.14.10. From the repository root, run

~~~sh
python -m pip install -r requirements.txt
python -m pytest -q
python verify_release.py
~~~

The tests cover the model, agreement rules, packet predictions and simulation. The verification script compares the saved original and repeat runs, excluding machine-dependent timing.

## Reproduce the report

The [LaTeX report](docs/IP_Report.tex) covers seven settings with 20 matched maps per setting and 200 steps per mission. The five main methods account for 700 missions. One-draw voting adds 140 missions, for 840 in the report. The full development dataset and verification include another 280 exploratory missions. The repeat runs use the same seeds.

The following commands regenerate the full development dataset and figures, updating tracked result files. Use a fresh clone to keep your own run separate.

~~~sh
python sample_plans.py main never always exact_all reffastpac pactie vote cost vote1
python audit_sample_plans.py
python render_sample_plans.py
~~~

## Results and source

- [Summary of all seven settings](results/sample_plans/means.csv) and [paired comparisons](results/sample_plans/paired.csv)
- [Candidate algorithms and experiment runner](sample_plans.py)
- [Grid and information gain](mrac/model.py), [verification](mrac/algorithms.py), [message exchange](mrac/simulation.py)
- [Earlier experiments and setup notes](DEVELOPMENT.md)

With four moves, a uniform prior and a reliable link, bundled ENFORCEAC averaged 172.9 packets, Sample Vote 79.4 and Packet Cost 77.4. All three maintained agreement throughout these missions. Both sampling methods took longer to plan. Packet counts measure transmissions, not transmitted bytes or energy.

The implementation follows Kundu, Rafaeli and Indelman, *Multi-Robot Communication-Aware Cooperative Belief Space Planning with Inconsistent Beliefs: An Action-Consistent Approach*, IROS 2024. The numerical results here come from this independent simulator.

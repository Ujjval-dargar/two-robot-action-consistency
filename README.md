# Two-robot action consistency

Sample Vote and Packet Cost coordinate two robots searching a 5 × 5 grid. The simulator compares them with always sharing, never sharing and bundled ENFORCEAC using VERIFYAC. A one-pair vote is included for the sampling-budget experiment.

## Run

Use Python 3.11 or newer. For a single 200-step mission per method in setting A, run

~~~sh
python -m pip install "numpy>=2.0,<3" "scipy>=1.13,<2"
python main.py
~~~

To run the seven report settings with 20 matched maps each (840 missions), use

~~~sh
python main.py --case all --seeds 20 --workers 6
~~~

The console shows mean disagreements (Not-AC), delivered one-way packets (COMM), transmitted readings and planning seconds per mission. Timing varies by machine.

| Case | Moves | Blocked steps | Initial belief |
|---|---:|---:|---|
| A / B | 4 | 0 | Uniform / informative |
| C / D | 8 | 0 | Uniform / informative |
| E / F | 8 | 20 | Uniform / informative |
| G | 8 | 30 | Uniform |

## Code

- [Candidate methods](mrac/candidates.py) score hypothetical histories by votes or expected packet cost.
- [Coordination](mrac/algorithms.py) implements the local checks and communication rules.
- [Simulation](mrac/simulation.py), [grid model](mrac/model.py) and [history generation](mrac/spaces.py) define the experiments.

This is an independent implementation based on Kundu, Rafaeli and Indelman (IROS 2024). The proposed methods check agreement on the current move under synchronized communication. VERIFYAC checks all possible missing histories.

# Two-robot action consistency

Two robots search a 5 × 5 grid using noisy local observations. The experiment measures how often the robots disagree and how many packets they exchange. All simulation and experiment code is in [main.py](main.py).

## Algorithms

- [Sample Vote](main.py#L279) gives every locally optimal plan a vote from each simulated robot across 32 pairs of histories.
- [Packet Cost](main.py#L285) predicts how many packets each proposal saves, including the possibility of a reply. It uses 8, 32 or 64 pairs.
- [VERIFYAC and ENFORCEAC](main.py#L225) check possible histories and bundle the pending readings of each selected sender.
- [Communication protocol](main.py#L320) checks the shared proposal against each robot's actual local information. Both candidates assume synchronized rounds, known positions and a shared random seed.

The comparison also includes never sharing (Baseline-II), always sharing when possible (Baseline-I), and voting with a single pair to measure the effect of sample count.

## Run

Use Python 3.11 or newer with NumPy and SciPy. From the repository directory, run

~~~sh
python -m pip install "numpy>=2.0,<3" "scipy>=1.13,<2"
python main.py
~~~

The default runs setting A with seed 30 for all six methods. To run all 840 missions from the report, use

~~~sh
python main.py --case all --seeds 20 --workers 6 --outdir results
~~~

Each mission lasts 200 steps. Choose a single case with --case A through --case G. The --seeds option selects 1 to 20 maps starting at seed 30. Workers run independent missions in parallel.

| Case | Moves | Blocked steps | Initial belief |
|---|---:|---:|---|
| A / B | 4 | 0 | Uniform / informative |
| C / D | 8 | 0 | Uniform / informative |
| E / F | 8 | 20 | Uniform / informative |
| G | 8 | 30 | Uniform |

## Output

The program prints averages and writes two files to the output directory, replacing files of the same names on subsequent runs.

- **missions.csv** stores one row per case, method and seed.
- **summary.json** stores mean results by case and method.

Not-AC counts steps with different joint plans. COMM counts delivered one-way packets. Readings counts the observations packed into them. Planning seconds exclude network delays and vary by machine.

This independent simulator builds on Kundu, Rafaeli and Indelman (IROS 2024). The proposed methods check agreement on the current move. VERIFYAC checks all possible missing histories.

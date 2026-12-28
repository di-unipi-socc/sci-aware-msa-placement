# SCI-aware microservice placement

This repository evaluates microservice placements in cloud–edge infrastructures.
Seven SWI-Prolog strategies rank nodes and search for low
[Software Carbon Intensity (SCI)](https://sci.greensoftware.foundation)
placements. An OR-Tools/SCIP mixed-integer model provides two baselines, one
optimising component emissions alone and one including data transfers.

The [experimental setup](EXPERIMENTAL_SETUP.md) describes the generators,
weights, solver, measurements and matching rules. The
[consolidated dataset](results/parquets/network-sci/raw-sci-aware.parquet)
contains **71,280 trials**. The original ESOCC results remain under
`results/parquets/exp-1` through `exp-3`.

## Reproduce the paper figures from the published results

Run the following commands from the repository root with [uv](https://docs.astral.sh/uv/)
and Python 3.12. This path reads the published Parquet directly. It requires
neither a running Ray cluster nor a SWI-Prolog installation.

```bash
uv sync --locked --python 3.12
uv run ipython results/notebooks/paper.ipynb
```

To run interactively, open [paper.ipynb](results/notebooks/paper.ipynb)
in a notebook editor, select the project `.venv` kernel and run all cells.

The notebook writes five PDFs to [results/plots/network-sci/paper/](results/plots/network-sci/paper/).

| PDF | Comparison |
|---|---|
| `objectives.pdf` | Component-only and total MILP objectives on matched peak and off-peak inputs |
| `boutique-quality.pdf` | Online Boutique SCI relative to the certified total optimum |
| `synthetic-gaps.pdf` | Median percentage gap by synthetic application size |
| `placement-time.pdf` | Heuristic and MILP placement times by infrastructure size |
| `milp-certification.pdf` | Certified and feasible synthetic MILP placements by problem size |

For the full analysis, run [network.ipynb](results/notebooks/network.ipynb).

```bash
uv run ipython results/notebooks/network.ipynb
```

The default settings generate 13 figures in `results/plots/network-sci/` and display
matching tables in the notebook. The first cell controls
`PAPER_K`, figure styling and the `EXPORT_TABLE_TEX`, `EXPORT_TABLE_CSV` and
`EXPORT_TABLE_HTML` flags. All three flags default to `False`. Set the desired formats to `True` and rerun all cells to write files under `results/tables/network-sci/`. Both
notebooks replace existing files with the same names.

## Rerun the experiments

Figure reproduction and a fresh solver run are separate workflows. **The
default experiment writes to the same Parquet path as the published dataset.**
Use a separate checkout for a rerun, or set `EXPERIMENT_NAME` to a fresh name
in [config.py](sci_aware_msa_placement/config.py) before starting. The shipped
grid already includes every strategy and both MILP objectives in one run.

### Check the environment

Install Python dependencies as above. Make [SWI-Prolog](https://www.swi-prolog.org/)
with MQI available on `PATH` on every worker before starting Ray. The final
heuristic batch used SWI-Prolog 11.0.4. OR-Tools supplies SCIP.

```bash
swipl --version
swipl -q -g "use_module(library(mqi)), halt"
uv run python -c 'from ortools.linear_solver import pywraplp; print(pywraplp.Solver.CreateSolver("SCIP").SolverVersion())'
uv run debug
```

`debug` runs one `DEBUG_CONFIG` placement and retains its generated Prolog
inputs under `debug-dir/`. It does not launch the grid.

### Run all 71,280 trials

With `RAY_ADDRESS = "auto"`, start a local Ray head only if no cluster is
already running. Each heuristic reserves 4 logical CPUs and each MILP reserves
16. At least one node must accommodate the largest reservation. Adjust
`HEURISTIC_CPUS_PER_TRIAL` and `MILP_CPUS_PER_TRIAL` to the available resources
if needed. SCIP uses one solver thread. Large instances can consume substantial RAM.

```bash
uv run ray start --head --port 0
uv run ray status # to check the cluster is running
uv run experiments
```

Ray Tune stores trial state in `output/<EXPERIMENT_NAME>/`. When the run
returns, the driver writes `results/parquets/<EXPERIMENT_NAME>/raw-sci-aware.parquet`.
No merge step is needed. Rerun the same command with the same experiment name
to restore an interrupted grid. Use a new name when changing the search space.

For a separate rerun, point `EXPERIMENT_NAME` in `network.ipynb` and `batch`
in `paper.ipynb` at its directory name. The paper notebook checks the published
sample counts. Hardware and solver timeouts can change how many optima are
certified. See [validation and sample selection](EXPERIMENTAL_SETUP.md#validation-and-sample-selection)
before interpreting a new run.

## Code map

| Path | Purpose |
|---|---|
| [config.py](sci_aware_msa_placement/config.py) | Search space, seeds, resources, solver settings and output paths |
| [builder.py](sci_aware_msa_placement/builder.py) | NetworkX generators and Prolog facts |
| [experiment.py](sci_aware_msa_placement/experiment.py) | Trial execution and Prolog validation |
| [optimum.py](sci_aware_msa_placement/optimum.py) | OR-Tools/SCIP model |
| [main.py](sci_aware_msa_placement/main.py) | Ray Tune, reference matching and Parquet export |
| [prolog/](prolog/) | Placement constraints, node scores, search and SCI calculations |

## Weighted top-k queries

Load the application, infrastructure and `prolog/placement.pl` before running these queries.

All Prolog strategies use one top-k engine, choosing the minimum total SCI
(components plus network) among the first K eligible placements. Node scores
are the normalized green, capacity and closeness scores:

| Helper | Greenness | Capacity | Closeness |
|---|---:|---:|---:|
| `greenonly(K)` | 1 | 0 | 0 |
| `capacityonly(K)` | 0 | 1 | 0 |
| `networkonly(K)` | 0 | 0 | 1 |
| `balanced(K)` | 0.3 | 0.3 | 0.3 |

`networkonly` ranks nodes by closeness; it does not minimize network SCI alone.
The generic mode `weighted(K,G,C,N)` accepts custom nonnegative weights.
Weights are ranking coefficients, not emission coefficients. Equal balanced
weights need not sum to one to produce the same node ordering.

`placement/6` accepts a mode and a reporting scope. Bare helpers default to descending normalized
resource requirements. Wrap a mode in `ordered(resources,Mode)` or
`ordered(traffic,Mode)` to select a static, precomputed service order. Traffic
is descending probability-weighted incident GB across endpoint interactions.

```prolog
placement(greenonly(100), components_and_network, App, P, SCI, Nodes).
placement(ordered(traffic, networkonly(100)), components_and_network, App, P, SCI, Nodes).
placement(ordered(resources, balanced(100)), components_and_network, App, P, SCI, Nodes).
placement(ordered(traffic, weighted(100,0.2,0.3,0.5)), components_and_network, App, P, SCI, Nodes).
```

## Citation

> [Jacopo Massa](https://pages.di.unipi.it/massa), [Stefano Forti](https://pages.di.unipi.it/forti), Sara Bruschi, [Jacopo Soldani](https://pages.di.unipi.it/soldani), [Antonio Brogi](https://pages.di.unipi.it/brogi)<br>
> [**SCI-Aware Application Placement in the Cloud-Edge Continuum**](https://doi.org/10.1007/978-3-032-37831-6_6), <br>
> Service-Oriented and Cloud Computing (ESOCC 2026), Lecture Notes in Computer Science, vol. 16834, pp. 87–101, Springer, 2026.

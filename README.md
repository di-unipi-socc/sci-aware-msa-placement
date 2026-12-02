# SCI-aware Micro-service Application placement

SCI-aware MSA placement is an experimental framework for evaluating microservice
application placement strategies under [Software Carbon Intensity](https://sci.greensoftware.foundation)
 (SCI)-aware objectives.

The project adopts a declarative methodology based on SWI-Prolog to model
microservice applications, infrastructure resources, placement constraints, and
SCI-aware optimisation goals. Placement strategies are expressed as logical
predicates, making the decision process explicit, inspectable, and extensible.

## Repo structure

```text
.
├── data/
│   ├── applications/              # Prolog application examples
│   └── infrastructures/           # Prolog infrastructure examples
├── prolog/                        # Placement model, heuristics, and Prolog utilities
├── results/
│   ├── notebooks/                 # Result cleaning and plotting notebooks
│   └── parquets/                  # Raw experiment outputs
├── sci_aware_msa_placement/
│   ├── builder.py                 # Application and infrastructure generation
│   ├── config.py                  # Ray grid and generator parameters
│   ├── experiment.py              # Single experiment execution
│   ├── main.py                    # Ray Tune entrypoints
│   └── utils.py                   # Shared parsing and path helpers
└── README.md
```

## How to use
### Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) for dependency management
- [SWI-Prolog](https://www.swi-prolog.org/) available on `PATH`

Install the Python dependencies:

```bash
uv venv # recommended to avoid conflicts with system packages
uv sync
```

### Run the Full Experiment

Start or connect to a Ray cluster, then run the main entrypoint:

```bash
uv run ray start --head --port 0
uv run experiments
```

Run the single configuration defined as `DEBUG_CONFIG` in `config.py` with:

```bash
uv run --active debug
```

Its generated inputs remain available in `debug-dir/`. Change `DEBUG_DIR` in
`sci_aware_msa_placement/config.py` to use another location.

Results are saved as:

```text
results/parquets/network-sci-milp-v1/raw-sci-aware.parquet
```

Each Ray Tune trial generates its Prolog inputs in a temporary directory and
deletes them after execution. Its result dictionary is collected with the
other trials in the final Parquet file. Debug inputs remain available in
`debug-dir/`.

The Ray Tune search space is defined in
`sci_aware_msa_placement/config.py` and covers:

- synthetic Erdős–Rényi and Barabási–Albert applications with 10, 20, and 40 services
- the 10-service Online Boutique topology with randomized requirements and traffic
- synthetic infrastructures with 16, 32, 64, 128, 256, and 512 nodes
- native NetworkX Erdős–Rényi, Barabási–Albert, and Internet AS graphs
- sparse, medium, and dense infrastructures with target mean degree 2, 4, and 8
- fixed topology-density scenarios by default: ER-dense, BA-medium, and AS-sparse
- component-only and component-plus-network SCI
- SCIP MILP placements (with certified optimum references) and weighted top-k placements
- multiple seeds, independent top-k values and static resource/traffic service orders
- RENATER Montpellier peak and off-peak route profiles
- network embodied emissions fixed to zero
- random resource profiles independent of application requirements
- component and network operational and embodied SCI outputs

All scenarios use the random generator, with the same resource profiles and
parameter ranges as before. `optimum` solves an OR-Tools/SCIP MILP separately
for component-only and component-plus-network SCI, with a configurable timeout.
Only certified optima are joined to the corresponding heuristic results;
missing baseline references remain null. No artificial node classes are used.
See `EXPERIMENTAL_SETUP.md` for the formulation, ranges and result schema.

Set `FIX_TOPOLOGY_DENSITY = False` in `config.py` to evaluate all nine
topology-density combinations instead of the three fixed scenarios.

Existing Ray Tune state is restored by default. Unfinished trials resume and
errored trials restart according to the `RESUME_*` and
`RESTART_ERRORED_TRIALS` settings in `config.py`.

The current heuristic experiment is `network-sci-heuristics-v3`; do not resume
an older heuristic experiment after changing this grid. Four strategies use
K=1/100/1000 and both static service orders, for **30,240 heuristic trials**.
The 2,520 MILP trials are independent of service order and can be run separately
with `HEURISTICS = ["optimum"]` and an appropriate experiment name. Existing
certified MILP results remain reusable because inputs and objectives are unchanged.
CPU reservations, thread counts, timeouts and input ranges are unchanged.
`MILP_TIMEOUT_SECONDS = None` disables the MILP timeout. Feasible incumbents
are saved but never used as certified optimum references.

### Weighted top-k queries

All Prolog strategies use one top-k engine, choosing the minimum total SCI
(components plus network) among the first K eligible placements. Node scores
are the unchanged normalized green, capacity and closeness scores:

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

`placement/6` is unchanged. Bare helpers default to descending normalized
resource requirements. Wrap a mode in `ordered(resources,Mode)` or
`ordered(traffic,Mode)` to select a static, precomputed service order. Traffic
is descending probability-weighted incident GB across endpoint interactions.

```prolog
placement(greenonly(100), components_and_network, App, P, SCI, Nodes).
placement(ordered(traffic, networkonly(100)), components_and_network, App, P, SCI, Nodes).
placement(ordered(resources, balanced(100)), components_and_network, App, P, SCI, Nodes).
placement(ordered(traffic, weighted(100,0.2,0.3,0.5)), components_and_network, App, P, SCI, Nodes).
```

K values remain separate runs with independent timings; there are no reused
enumeration checkpoints. Experiment parameters record `service_order` alongside
`heuristic`, while the exported Parquet also contains K and all three weights.
Only MILP uses both search scopes; heuristic component-only values are derived
from the saved placement for analysis.

### Analyse Results

`results/notebooks/merge_results.py` combines separate heuristic and MILP
Parquets. Reference joins ignore the service order, but preserve it on each
heuristic row. Old MILP exports need no regeneration. Historical heuristic
Parquets are interpreted with their original resource or traffic ordering.

`results/notebooks/network.ipynb` reads the merged Parquet, filters by
`service_order`, and produces separate figures for resources and traffic.
Order-independent MILP rows are reused only in plotting views, not trial counts.
Only certified references are used for absolute, percentage and ratio gaps.

## Citation

The accompanying paper:

> [Jacopo Massa](https://pages.di.unipi.it/massa), [Stefano Forti](https://pages.di.unipi.it/forti), Sara Bruschi, [Jacopo Soldani](https://pages.di.unipi.it/soldani), [Antonio Brogi](https://pages.di.unipi.it/brogi)<br>
> **SCI-aware application placement in the cloud-edge continuum**, <br>	
> [12th European Conference on Service-Oriented and Cloud Computing](https://conf.researchr.org/home/esocc-2026), ESOCC 2026.

has been accepted for publication, other metadata will be added here once available.

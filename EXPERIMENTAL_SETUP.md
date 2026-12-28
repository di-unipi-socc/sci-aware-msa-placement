# Experimental setup

## Reproduction

Run these commands from the repository root with uv and Python 3.12. To
rebuild the paper figures from the supplied data, only the first two commands
are needed. The third runs the broader analysis.

```bash
uv sync --locked --python 3.12
uv run ipython results/notebooks/paper.ipynb
uv run ipython results/notebooks/network.ipynb
```

Both notebooks read `results/parquets/network-sci/raw-sci-aware.parquet`.
The 5 paper PDFs go to `results/plots/network-sci/paper/`. The full
analysis writes 13 PDFs one level above. See the [README](README.md) for
filenames, optional table exports and instructions for a separate rerun.

To regenerate the data, install SWI-Prolog with MQI and use a separate
checkout to preserve the published Parquet. Start Ray only if the cluster is
not already running. A full run includes the MILP and heuristic trials together.

```bash
swipl -q -g "use_module(library(mqi)), halt"
uv run debug
uv run ray start --head --port 0
uv run experiments
```

## Grid

[config.py](sci_aware_msa_placement/config.py) defines the complete grid.
An **input** fixes the application, infrastructure and seed. A **case** adds
one route profile. A **trial** evaluates one placement configuration on a case.

| Dimension | Values |
|---|---|
| Application | Online Boutique (10 services), ER and BA (10, 20, 30, 40 services each) |
| Infrastructure size | 16, 32, 64, 128, 256, 512 nodes |
| Infrastructure topology and density | Erdős–Rényi (ER) dense, Barabási–Albert (BA) medium, Internet AS sparse |
| Seed | 151195, 30997, 50296, 42, 21297 |
| Route profile | Orsay–Montpellier peak day, off-peak day |
| Network embodied emissions | Disabled |
| Heuristic scope | `components_and_network` |
| Service order | `resources`, `traffic` |
| Search budget K | 1, 100, 1000 |
| MILP scopes | `components_only`, `components_and_network` |

Each of the 9 application configurations combines with 6 infrastructure
sizes, 3 topology/density pairs and 5 seeds. This gives 810 inputs and
1,620 cases. Each case has 42 heuristic trials (7 strategies × 2 orders × 3
budgets) and 2 MILP trials independent of order and K.

| Study | Inputs | Cases | Heuristic trials | MILP trials | Total |
|---|---:|---:|---:|---:|---:|
| Online Boutique | 90 | 180 | 7,560 | 360 | 7,920 |
| Synthetic | 720 | 1,440 | 60,480 | 2,880 | 63,360 |
| **Total** | **810** | **1,620** | **68,040** | **3,240** | **71,280** |

## Application and infrastructure generation

[builder.py](sci_aware_msa_placement/builder.py) uses NetworkX. Synthetic
applications use ER with edge probability 0.20 or BA with two attachments.
The generator shuffles graph edges, distributes them round-robin across up
to six endpoints and normalises random endpoint weights to sum to one.
Online Boutique retains the service graph, endpoint interactions and
probabilities from [the application file](data/applications/online-boutique/applicationFULLms-realistic.pl).
All applications use synthetic service requirements and transfer volumes.

| Application parameter | Range |
|---|---|
| CPU | 0.25–1.50 vCPU |
| RAM | 0.50–4 GB |
| Inbound/outbound bandwidth | 0.01–0.40 each |
| Time in reserve | 0.10–1.00 |
| Interaction volume | 0.00005–0.005 GB/invocation |
| Functional units | 25,000,000/year |

CPU and RAM are independently sampled; services can share nodes subject to
CPU, RAM and inbound/outbound bandwidth capacities. Endpoint probabilities
weight both component and network contributions. Component incidence counts
one occurrence per service per endpoint; network SCI counts every interaction.

| Node profile | Share | vCPU | RAM GB | Bandwidth | kW/vCPU | Embodied kgCO2eq |
|---|---:|---:|---:|---:|---:|---:|
| edge_small | 30% | 2 | 4 | 1 | 0.003 | 125 |
| edge_medium | 30% | 4 | 8 | 2.5 | 0.004 | 250 |
| edge_large | 20% | 8 | 16 | 5 | 0.005 | 500 |
| cloud_medium | 15% | 16 | 32 | 10 | 0.007 | 1000 |
| cloud_large | 5% | 32 | 64 | 25 | 0.009 | 2000 |

Node counts use largest-remainder allocation and shuffled profile assignments.
Lifetime is uniform over 2–4 years, PUE over 1.1–1.6 and CI over 0.03–0.9.
Physical links sample 5–1,000 km. Infrastructure sizes are 16, 32, 64, 128, 256
and 512 nodes; native NetworkX ER, BA and Internet-AS generators are used.
Fixed topology/density pairs are ER/dense, BA/medium and IAAG/sparse, targeting
mean degrees 8, 4 and 2. `FIX_TOPOLOGY_DENSITY = False` enables their Cartesian
product. Disconnected components are joined; all-pairs shortest-path distances
are written as end-to-end `route/4` facts. All app/infra-size combinations are
retained, including applications with more services than infrastructure nodes.

All routes in a case share the same activity profile. Table III of
[Ficher et al. (2021)](https://doi.org/10.1109/ICIN51074.2021.9385551)
reports operational intensities of 0.000793 and 0.001400 kgCO2eq/GB for
Orsay–Montpellier on peak and off-peak days, respectively. We assume a
700 km reference distance and scale the coefficients by route length / 700.
This linear scaling is a modelling assumption. Co-located transfers cost zero. Network embodied is disabled by
default; when enabled, its coefficient is 0.000493 kgCO2eq/GB. Component embodied
continues to be included, following the original Prolog formula.

## OR-Tools/SCIP optimum

`optimum` is a separate Python baseline, not a Prolog placement heuristic.
Binary x(service,node) variables enforce exactly one node per service; four
resource constraints per node enforce CPU/RAM/bandwidth capacities. Individually
ineligible assignments are omitted. Component costs match the Prolog formulas,
including time in reserve, per-endpoint incidence weights, embodied allocation
and functional-unit normalization. Structured inputs use the same numeric
precision as generated Prolog facts.

For the combined scope, each interacting service pair has a continuous unit
flow on the directed arcs of the generated physical graph. At node n,
outflow minus inflow equals x(source,n) minus x(target,n). Arc cost is expected
GB per invocation times the selected emissions reference times distance/700.
With integral endpoint assignments, the minimum flow cost is the shortest-path
cost, exactly the routing model used in Prolog, up to floating-point rounding.
Co-located endpoints need no flow. Link capacities are not added: the Prolog
model constrains node bandwidth, not physical-link aggregate traffic.
This formulation avoids service-pair × node-pair product variables.

`MILP_TIMEOUT_SECONDS = None` leaves SCIP without a time limit. A
positive value sets a solve limit in seconds. A timed-out incumbent is never
used as a certified optimum. Relative and absolute MIP gap limits are zero;
feasibility tolerance, objective scaling and thread count are in `config.py`.
Only solver status `OPTIMAL` supplies a certified optimum reference. A
`FEASIBLE` incumbent is retained with its placement, Prolog-evaluated SCI,
solver objective and best bound; after validation it has `success=True`,
but is never used as an optimum reference. Statuses without an incumbent
remain explicit failed baseline rows. Optimality is certified
within the solver's numerical tolerances, not exact rational arithmetic.
Every returned placement is validated and its four SCI contributions are
recomputed by Prolog. For certified optima and component-only placements,
MILP and Prolog objectives must agree within configured tolerances. For a
network-inclusive feasible incumbent, Prolog may find a lower cost by using
shortest routes for the same assignment; its cost must not exceed the solver
objective beyond those tolerances. Large instances may still exhaust memory;
saving an incumbent requires the solver to return normally.

## Weighted top-k strategies

| Strategy | Greenness | Capacity | Closeness |
|---|---:|---:|---:|
| greenonly(K) | 1 | 0 | 0 |
| capacityonly(K) | 0 | 1 | 0 |
| networkonly(K) | 0 | 0 | 1 |
| balanced(K) | 0.3 | 0.3 | 0.3 |
| green-capacity | 0.5 | 0.5 | 0 |
| green-network | 0.5 | 0 | 0.5 |
| capacity-network | 0 | 0.5 | 0.5 |

The three pair labels map to `weighted(K,G,C,N)` in the grid. Greenness
equally weights normalised operational intensity (power per vCPU × PUE ×
carbon intensity) and annualised node manufacturing emissions. Capacity
rewards available CPU, RAM and both bandwidth directions equally. Closeness
uses shortest-path distances in km. Its score is one minus the ratio of
node closeness to maximum closeness.

All strategies share one top-k engine. The configurable generic form is
`weighted(K,G,C,N)`. Zero
weights skip the unused metric. The node list is sorted by ascending weighted
score. Service order is chosen once before placement enumeration: `resources`
sorts descending normalized CPU/RAM/bandwidth demand; `traffic` sorts descending
probability-weighted incident GB. These orderings are static, with no residual
resource or traffic-score updates during search.

Every heuristic minimizes total SCI among the first K eligible placements,
with K=1/100/1000 executed independently. Both component-only and total SCI are
available from the four saved contributions; changing the reported scope does
not change heuristic candidate selection. MILP instead optimizes each scope
separately. `networkonly` means closeness-only node ranking, not a network-only
objective.

## Reference matching

A baseline is solved once per case and scope. The export matches references
by seed, application topology and size, infrastructure topology, density and
size, route profile and coefficients, network embodied setting and objective.
MILP rows have no service order or K. The same certified reference serves all
heuristics on a case. Missing certificates leave the corresponding gaps null.

## Execution and outputs

| Setting | Heuristic | MILP |
|---|---|---|
| Ray CPU reservation per trial | 4 | 16 |
| Limit | 1,800 s Prolog query | 3,600 s SCIP solve |
| Recorded `time` | Prolog CPU seconds | Model construction plus solve wall-clock seconds |

SCIP uses one thread, an objective scale of 1e9 and feasibility tolerance
1e-9. Prolog validation uses relative and absolute tolerances of 1e-8 and
1e-12. Ray CPU reservations control concurrency. They do not set solver
threads. The two timing measurements use different clocks.

Ray Tune stores state under `output/network-sci/`. By default the driver
restores a compatible run, resumes unfinished trials and restarts Ray trials
in the error state. A completed trial that returned `success=False` is not
automatically a Ray error. Use a fresh experiment name for a different grid.
Each trial generates temporary Prolog inputs. Only the single debug run
retains them in `debug-dir/`.

The output includes placement, node count, execution status, timing,
strategy weights, service order and K. The four measured SCI fields are
`component_operational_sci`, `component_embodied_sci`,
`network_operational_sci` and `network_embodied_sci`. Sum them for total
SCI even when `objective_sci` only covers components. Stored SCI is in
kg CO₂e per functional unit. The paper notebook converts to mg per request
and the full notebook uses g per functional unit for absolute SCI figures.

## Validation and sample selection

Check the published file or change the path to audit a fresh run.

```bash
uv run python - <<'PY'
import pandas as pd
from sci_aware_msa_placement.main import CONFIG_COLUMNS

df = pd.read_parquet("results/parquets/network-sci/raw-sci-aware.parquet")
milp = df.heuristic.eq("optimum")
assert len(df) == 71280 and milp.sum() == 3240
assert not df.duplicated(list(CONFIG_COLUMNS.values())).any()
print(df.success.value_counts(dropna=False))
print(pd.crosstab(df.loc[milp, "scope"], df.loc[milp, "solver_status"]))
PY
```

The following counts describe the published data. A fresh run can yield
different timings, incumbents and certificates under the same time limit.

- **Budget comparison.** Compare K = 100 and 1000 with K = 1 on matched
  successful runs. The 1,620 cases need no optimal reference. Report mean
  per-case percentage SCI reduction and median runtime factor.
- **Placement quality.** At K = 1, divide total SCI by the certified total
  optimum. Percentage gap is 100 × (ratio − 1). The 1,342 certified cases
  include 180 Online Boutique and 1,162 synthetic cases. The other 278
  combined-objective MILP runs returned validated feasible incumbents.
- **Objective comparison.** Require both objectives to be certified under
  both profiles. This leaves 658 inputs (90 Online Boutique and 568 synthetic).
  Score both placements on total SCI. For each profile, average the individual
  savings 100 × (1 − total SCI of joint optimum / total SCI of component-only
  placement). Different tied component optima may yield different network costs.
- **Timing and certification.** Include validated feasible MILP runs in
  timing summaries. The paper pools the 14 heuristic/order combinations at
  K = 1 and counts each combined MILP once. The synthetic certification
  heatmap pools both profiles, with 60 trials per size pair.

`paper.ipynb` asserts the published grid and certificate counts. If a new
run fails these checks, inspect its failures and certificate coverage before
adapting the analysis. Keep uncertified placements out of optimality gaps.

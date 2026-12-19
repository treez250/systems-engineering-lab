# Benchmarks and load generators

| Tool | What it measures | Module |
|---|---|---|
| `labs/03-latency/bench.py` | Single operations, from a function call to an HTTP round trip | 3 |
| `labs/03-latency/voice_pipeline.py` | Simulated stage-by-stage delay of a translated voice turn | 3 |
| `labs/common/loadgen.py` (`./lab load`) | Closed-loop API traffic, with optional concurrency steps | 5, 8 |
| `labs/04-postgres/explain.py` | Query plans, time and pages touched | 4 |
| `labs/07-incident/traffic.py` | Steady traffic with a live 5-second timeline | 7 |
| `labs/09-capacity/load.py` | Open-loop publish rate steps against the fan-out service | 9 |

## Workload descriptions

- **Closed loop:** each worker waits for an answer before sending the next request. Good for "how fast can it go"; hides overload, because clients slow down with the server.
- **Open loop:** requests leave on a timetable regardless of answers, like real users. Use it to find a ceiling.
- **Mixes:** `./lab load --mix create=5,get=3,list=1,lifecycle=1` sets the relative weight of each operation. `lifecycle` creates a call and walks it to `completed`.

Record the machine, versions and command with every number. See `results/README.md`.

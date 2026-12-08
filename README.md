# Smart Freight & Supply Chain Optimization

A freight planning prototype for consolidating shipments and comparing truck utilization, transport cost and empty mileage. The project uses synthetic shipments on three Moroccan transport lanes. It is intended as a reproducible portfolio demo, not a production transport management system.

## Why this project

A planner can dispatch the same volume using different numbers of trucks depending on how shipments are grouped. The aim here is to compare a simple dispatch policy with a capacity-aware consolidation policy without changing the route, carrier, dispatch date or delivery deadline of any shipment.

## Architecture

```mermaid
flowchart TD
    A[Shipment CSV] --> B[Validation and deduplication]
    B --> C[Accepted shipments]
    B --> D[Rejected rows]
    C --> E[Next-fit baseline]
    C --> F[First-fit decreasing]
    E --> G[Scenario comparison and fallback]
    F --> G
    G --> H[SQLite reporting tables]
    H --> I[CSV exports and HTML dashboard]
    H -.-> J[Power BI reporting design]
```

## Quick start

Python 3.10+ is recommended. The local pipeline only uses the standard library.

```bash
python src/freight.py
python -m unittest discover -s tests -v
```

Open `outputs/dashboard.html` in a browser. Use `outputs/freight.sqlite` with a SQLite client or import the generated CSV files into Power BI. The existing demo input is reproducible from a fixed random seed; delete `data/shipments.csv` to regenerate it. The pipeline rebuilds its reporting database on each run, so do not point it at a production database.

## Planning logic

- Next-fit: place shipments in arrival order in the current truck, opening a new one when capacity is insufficient.
- First-fit decreasing: sort shipments from largest to smallest and place each in the first truck with enough free space.
- Both methods partition shipments by route, carrier, planned dispatch date and delivery deadline. Each shipment stays intact.
- Capacity is 13.60 loading metres per truck. Integer hundredths of a loading metre avoid floating-point capacity errors.
- If first-fit decreasing uses more trucks than next-fit for any group, retain that group's baseline plan. This avoids increasing modeled cost under the fixed-per-trip assumptions. The heuristic is not a proof of global optimality.

## Demo results

| KPI | Baseline | Consolidated plan |
|---|---:|---:|
| Trucks | 255 | 240 |
| Loading metres | 2,774.40 | 2,774.40 |
| Capacity utilization | 80.00% | 85.00% |
| Modeled transport cost (EUR) | 219,840 | 207,200 |
| Modeled empty mileage (km) | 8,475 | 8,000 |

The demo processes 540 valid shipments and rejects 3 invalid or duplicate rows. The consolidated plan uses 15 fewer trucks (5.88%), raises utilization by 5 percentage points and reduces modeled cost by EUR 12,640 (5.75%). Empty mileage falls by 475 km in the model. The historical on-time rate is 79.44%; no improvement in punctuality is claimed because the optimized plan has not been operated.

All results are synthetic and are reproduced by `outputs/metrics.json`. The baseline is a deliberately simple next-fit policy, not a measured carrier or company baseline.

## Repository layout

```text
src/freight.py            # validation, planning and report generation
data/shipments.csv        # synthetic shipment data
sql/                     # relational model and KPI views
spark/                   # optional PySpark aggregation example
tests/                   # automated local checks
docs/                    # data dictionary, planning assumptions, Power BI guide
outputs/                 # sample reports, dashboard, test log and SQLite database
```

## Scope and next steps

The Python/SQLite implementation is executed locally and tested. The optional PySpark example is supplied but has not been run in this environment. A Power BI import and DAX guide is included; no PBIX file or deployed report is claimed. Real deployment would also require weight, volume, equipment type, loading sequence, time windows, driver-hour constraints, actual carrier contracts and a calibrated empty-mileage model. No company data is included.

## References

- [Python sqlite3 documentation](https://docs.python.org/3/library/sqlite3.html)
- [Google OR-Tools: bin packing](https://developers.google.com/optimization/pack/bin_packing)
- [Apache Spark SQL guide](https://spark.apache.org/docs/latest/sql-programming-guide.html)
- [Power BI star schema guidance](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)

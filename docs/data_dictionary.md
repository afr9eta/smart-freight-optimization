# Data dictionary

## Shipment input

| Field | Type | Meaning |
|---|---|---|
| shipment_id | string | Unique shipment identifier |
| route | string | R01, R02 or R03; references the route lookup |
| dispatch_date | ISO date | Planned date of departure |
| due_date | ISO date | Delivery deadline |
| actual_delivery_date | ISO date | Synthetic historical delivery date, used only for descriptive reporting |
| carrier | string | Synthetic carrier code |
| load_cm | integer | Hundredths of one loading metre (LM); range 1–1360 |

Route lookup fields: `route`, `origin`, `destination`, `loaded_km`, `cost_cents` (EUR cents per truck), `empty_km` (assumed empty kilometres per truck). Distances and costs are illustrative, not official road measurements or quotations.

## Reporting model

- `routes`: one row per lane.
- `shipments`: one row per accepted shipment.
- `trucks`: one row per planned truck in each scenario. `method` is `next_fit` or `optimized`.
- `assignments`: one row per shipment and scenario, linked to a truck.
- `scenario_kpis`: one row per planning scenario.
- `route_kpis`: one row per route and scenario.
- `carrier_kpis`: historical shipment-level service metrics, not scenario predictions.
- `shipment_assignments`: flattened assignment export for the optional Spark job.

Invalid rows are written to `outputs/rejected_shipments.csv`, with a reason. The first valid occurrence of a shipment ID is retained.

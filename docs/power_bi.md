# Power BI report setup

The local HTML dashboard can be opened without Power BI. For a Power BI version, import `outputs/scenario_kpis.csv`, `outputs/route_kpis.csv` and `outputs/carrier_kpis.csv` as Scenario, Route and Carrier respectively. These are separate aggregate tables at different grains; avoid joining them directly or summing their metrics together.

Create cards for truck count, utilization, cost and empty mileage. Use a clustered column chart comparing `method` for each route, and a separate carrier service table. Use scenario rows as-is for total KPIs. For measures that aggregate routes, use weighted utilization rather than averaging route percentages; import a truck-level export or assignment data to calculate numerator and denominator.

Example DAX using the Scenario table (one row per scenario):

```dax
Baseline Trucks = CALCULATE(SUM(Scenario[trucks]), Scenario[method] = "next_fit")
Optimized Trucks = CALCULATE(SUM(Scenario[trucks]), Scenario[method] = "optimized")
Trucks Avoided = [Baseline Trucks] - [Optimized Trucks]
Truck Reduction % = DIVIDE([Trucks Avoided], [Baseline Trucks])
Baseline Cost = CALCULATE(SUM(Scenario[cost_eur]), Scenario[method] = "next_fit")
Optimized Cost = CALCULATE(SUM(Scenario[cost_eur]), Scenario[method] = "optimized")
Modeled Savings = [Baseline Cost] - [Optimized Cost]
```

Format Truck Reduction % as a percentage. Label monetary values as modeled EUR. Keep historical delivery KPIs separate from optimization scenario metrics. The PBIX report has not been authored or tested.

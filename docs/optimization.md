# Optimization methodology

For each compatible group, let s_i be the shipment size in hundredths of a loading metre, C = 1360, x_ij = 1 if shipment i is assigned to truck j, and y_j = 1 if truck j is used.

The ideal bin-packing model minimizes sum(y_j), subject to:

- sum_j x_ij = 1 for every shipment i;
- sum_i s_i x_ij <= C y_j for every truck j;
- x_ij and y_j are binary.

The code uses a heuristic rather than solving this integer program exactly. Next-fit is order-dependent; first-fit decreasing sorts by descending size, then checks all open trucks. A group-level fallback prevents an increase in truck count. Both plans use the same capacity and grouping rules.

## KPI calculations

- Utilization = total assigned loading metres / total available loading metres × 100.
- Modeled transport cost = sum of route-specific fixed cost per dispatched truck.
- Empty mileage = sum of route-specific assumed empty kilometres per dispatched truck.
- Historical on-time rate = shipments delivered by the deadline / shipments with validated dates × 100.
- Truck savings = baseline truck count minus optimized count.

No delay or cost outcome from a real operation is inferred. The simulation does not represent vehicle weight, volume, axle load, trailer compatibility, inventory, scheduling within the day, or actual return journeys.

# Design note (short: 1-2 pages)

## Architecture
<!-- One line per module: what it does. Why calculations are separate from main.py. -->

## Inheritance
<!-- ReplenishmentPolicy -> FixedQuantityPolicy, OrderUpToPolicy. Why the engine needs only order_quantity(). -->

## Python types we chose
<!-- dict for products keyed by id, list/tuple for sales rows, set for duplicate checks. Why. -->

## Money and rounding
<!-- Integer cents for stored amounts; averages as float, rounded to 2 decimals when printed. -->

## Database structure
<!-- 4 tables, keys, constraints; repeated import + conflicting records rule. -->

## Storage extension (B)
<!-- Capacity rule, the two allocation rules, what we compare. -->

## Modelling assumptions
<!-- Historical sales = demand; Poisson; constant prices; next-morning delivery; final-day orders. -->

## Limitations
<!-- At least two. -->

## Output behaviour
<!-- Re-running replaces output files; each simulation run gets a new run_id in the database. -->

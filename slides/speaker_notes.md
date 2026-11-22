# Speaker notes: 5-minute presentation

Total speaking time: 5:00. Replace "Speaker 1..5" with names before presenting.
Every number below comes from `results/storage/policy_comparison.csv` (SHOP rows),
`results/storage/report.txt` or `results/storage/daily_simulation.csv`.

| Part (spec timing) | Slides | Speaker | Time | Clock |
|---|---|---|---|---|
| Problem and selected extension (45 s) | 1-2 | Speaker 1 | 0:45 | 0:00-0:45 |
| Architecture (75 s) | 3 | Speaker 2 | 0:35 | 0:45-1:20 |
| One meaningful design decision | 4 | Speaker 3 | 0:40 | 1:20-2:00 |
| Demonstration and results (2 min) | 5 | Speaker 4 | 1:00 | 2:00-3:00 |
| Interpretation of results | 6 | Speaker 5 | 1:00 | 3:00-4:00 |
| Limitations (1 min) | 7, left | Speaker 2 | 0:30 | 4:00-4:30 |
| Lessons learned | 7, right | Speaker 3 | 0:30 | 4:30-5:00 |
| Questions | 8 | all | - | - |

## Slide 1: Title (Speaker 1, 0:00-0:05)

Hi, we built a small business inventory and profitability simulator, and our
extension is B: a storage constraint.

## Slide 2: Problem (Speaker 1, 0:05-0:45)

A shop has to decide every day how much to reorder. Too much stock costs money:
we charge 2 cents per unit per day in holding cost and 1 euro for every product
order. Too little stock means lost sales, because unmet demand is gone for good.
Our shop has 8 products. We use 90 days of sales history to estimate demand and
then simulate 60 days. The extension adds one hard rule: total stock may never
exceed 300 storage units. So when the orders do not fit, which product gets cut,
and what does that cost the shop?

## Slide 3: Architecture (Speaker 2, 0:45-1:20)

The program is a pipeline of small modules that we can each test on their own.
config.py checks the settings, validation.py checks both CSV files and lists every
error. database.py imports into SQLite without duplicates and computes each product's
mean daily demand with SQL AVG. demand.py turns those means into one NumPy Poisson
array with seed 2026. One simulation engine uses the policies and the storage
limiter, and reporting.py writes the outputs. main.py only parses and prints.

## Slide 4: Design decision (Speaker 3, 1:20-2:00)

Our main design decision: one engine, with the policies done through inheritance.
The base class owns the shared rule: order only when stock is below the threshold of
20. The subclasses only decide how much: fixed quantity orders 40, order-up-to
orders 60 minus stock. The engine just calls order_quantity and never checks the
subclass. Storage plugs in through one hook, limit_orders, so the extension did not
change the engine. The same loop runs all six scenarios. We also store all money as
integer cents.

## Slide 5: Demo and results (Speaker 4, 2:00-3:00)

[Run the command live, or show the terminal output if time is tight.]
This one command validates the input, imports the 720 sales rows, prints the
summaries and runs six simulations. All six use the same demand array: two policies,
each with no cap, the product-ID rule and the margin rule. The chart shows the shop's
operating result. Note that the axis starts at 2,650 euros, so the differences are
real but small. The best run is run 5, order-up-to with the product-ID rule, at
2,775.00 euros. Both runs with the margin rule are the lowest of their policy:
2,738.36 and 2,710.84 euros. The table shows why: they lose 90 and 171 units of
demand, while the product-ID runs lose only 9 and 15.

## Slide 6: Interpretation (Speaker 5, 3:00-4:00)

So what do the numbers say? First, the report recommends run 5: 2,775.00 euros,
15 units lost, 99.44 percent fulfilment. Second, the cap does not have to hurt.
Run 5 beats the unconstrained order-up-to run by 28.74 euros, because the cap keeps
less stock on the shelf: holding cost is 304.10 instead of 354.34 euros. To be fair,
the unconstrained run also ends with 43 units still on order. Third, putting the
highest margin first sounds smart but backfires. Pen and Pencil have the lowest
margins, 50 and 40 cents, and the highest daily demand, so they are served last and
lose 56 and 115 units. Overall the product-ID rule beats the margin rule by 32.12
euros for fixed quantity and 64.16 for order-up-to. That is partly luck: Pen and
Pencil happen to be P002 and P003.

## Slide 7, left: Limitations (Speaker 2, 4:00-4:30)

These results have clear limits. We ran one seed only. Runs 5 and 2 are only
4.52 euros apart, so another seed could swap them, and we report no spread. Demand is
Poisson with a constant mean, so there is no trend, weekday effect or seasonality.
All eight products share the same threshold, quantity and target. And a product
that gets only part of its order still pays the full 1 euro order cost.

## Slide 7, right: Lessons learned (Speaker 3, 4:30-5:00)

What we learned. Agreeing on shared contracts early (integer cents, data shapes and
the product-ID order of the arrays) is what made integration work. Using one demand
array for every run makes the comparison fair. A hook kept the extension out of the
engine. And the obvious margin-first rule lost to the simple one, so test your
intuition against the output. Thank you.

## Slide 8: Questions (all)

Take questions. Reproduce with `python main.py --config config/storage.toml all`.

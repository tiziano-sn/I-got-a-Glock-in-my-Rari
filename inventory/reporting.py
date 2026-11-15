"""Write all output files into the configured output folder.   OWNER: Person D

Spec: "Required output files". Use the csv module and UTF-8.
Decide + document: running again REPLACES the files (simplest).

TODO
[ ] write_historical_summary(path, summaries)      historical_summary.csv
      (rows come from the SQL summaries in database.py)
[ ] write_daily_simulation(path, rows)             daily_simulation.csv
      columns: run_id, scenario, policy, day, product_id, opening_stock,
      received, demand, sold, lost, closing_stock, ordered, money columns
[ ] write_policy_comparison(path, results)         policy_comparison.csv
      one row per (scenario, policy) with the shop totals
[ ] write_report(path, results, config)            report.txt
      - policy comparison table (plain text)
      - recommendation backed by the numbers
      - assumptions (historical sales = demand, no shortages in history;
        Poisson demand; prices constant; orders arrive next morning)
      - at least two limitations
      - seed + effective configuration used
[ ] money helper: cents_to_text(12345) -> "123.45"

validation_report.txt is written by validation.py (Person A).
"""

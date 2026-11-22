"""Inventory and Profitability Simulator (extension B: storage constraint).

This folder is a Python "package": every .py file inside is one module
with ONE job. main.py (in the project root) is the only file that talks to
the user; everything here just does calculations and returns results.

    config.py      read + check the TOML settings              (Person A)
    validation.py  read + check the CSV files                  (Person A)
    database.py    SQLite tables, import, SQL summaries        (Person B)
    demand.py      NumPy Poisson demand                        (Person C)
    policies.py    replenishment policy classes (inheritance)  (Person C)
    simulation.py  the day-by-day simulation engine            (Person C)
    storage.py     extension B: capacity + allocation rules    (Person D)
    reporting.py   output CSV files and report.txt             (Person D)
    pipeline.py    connects the steps above for main.py        (integration)
"""

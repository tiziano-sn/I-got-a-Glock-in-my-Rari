"""Inventory and Profitability Simulator (extension B: storage constraint).

This folder is a Python "package": every .py file inside is one module
with ONE job. main.py (in the project root) is the only file that talks to
the user; everything here just does calculations and returns results.

    config.py      read + check the TOML settings              (Matthew)
    validation.py  read + check the CSV files                  (Matthew)
    database.py    SQLite tables, import, SQL summaries        (Isabel)
    demand.py      NumPy Poisson demand                        (Tiziano)
    policies.py    replenishment policy classes (inheritance)  (Tiziano)
    simulation.py  the day-by-day simulation engine            (Tiziano)
    storage.py     extension B: capacity + allocation rules    (Trinidad)
    reporting.py   output CSV files and report.txt             (Pieter)
    pipeline.py    connects the steps above for main.py        (Pieter)
"""

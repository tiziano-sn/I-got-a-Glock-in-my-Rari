"""Tests for inventory/simulation.py.            OWNER: Person C

[ ] small hand-calculated example: revenue, COGS, holding, ordering, result
[ ] stock conservation: initial + received - sold == final stock
[ ] stock never negative
[ ] order placed on day t arrives on day t+1, final-day order = outstanding
[ ] zero demand -> fulfilment rate "n/a", no crash
[ ] same seed -> identical results (reproducibility)
"""

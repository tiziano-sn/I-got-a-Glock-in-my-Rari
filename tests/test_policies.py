"""Tests for inventory/policies.py.              OWNER: Person C

[ ] stock == threshold -> no order (trigger is strictly below)
[ ] fixed quantity orders exactly `quantity`
[ ] order-up-to orders target - stock
[ ] invalid parameters (negative threshold, quantity 0, target < threshold) raise
"""

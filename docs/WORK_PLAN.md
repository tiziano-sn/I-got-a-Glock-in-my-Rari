# Work plan (extension B: storage constraint)

## How the pieces connect

```
config/storage.toml ─► config.py ─┐
data/*.csv ─► validation.py ──────┼─► database.py (SQLite) ─► SQL summaries ─┐
                                  │         │ mean daily demand              │
                                  │         ▼                                │
                                  │    demand.py (NumPy Poisson array)       │
                                  │         ▼                                │
                                  └─► simulation.py ◄─ policies.py           │
                                            │       ◄─ storage.py (ext. B)   │
                                            ▼                                ▼
                                       reporting.py ─► results/storage/*.csv, report.txt
main.py = the commands that call all of the above
```

## Who does what

| Person | Code they write | Tests | Reviews |
|---|---|---|---|
| **A** (input) | `config.py`, `validation.py` (+ `validation_report.txt`), `main.py` | `test_config.py`, `test_validation.py` | B's code |
| **B** (database) | `database.py`: tables, import without duplicates, 4 SQL summaries, saving runs | `test_database.py` | C's code |
| **C** (engine) | `demand.py`, `policies.py` (inheritance), `simulation.py` | `test_policies.py`, `test_simulation.py`, `conftest.py` example | D's code |
| **D** (extension + output) | `storage.py`, `reporting.py` (`historical_summary.csv`, `daily_simulation.csv`, `policy_comparison.csv`, `report.txt`) | `test_storage.py` | A's code |

Everyone also:
- writes the part of `docs/design_note.md` about their own modules,
- does 1–2 slides on their part,
- reads all the other modules before the oral exam (you'll be asked about code you didn't write).

C has the heaviest module, so A and B, who finish earlier, help with
`summarise()` in `simulation.py` and with the README.

## Decide together on day 1 (30 minutes; write the answers in design_note.md)

1. **Money is stored in integer cents** (1.20 € → `120`), converted only when printed.
2. **Product data shape**: `products = {"P001": {"name": ..., "category": ...,
   "purchase_cost": 120, "selling_price": 250, "initial_stock": 40}, ...}`
3. **Daily row shape** (the columns of `daily_simulation.csv`, see `reporting.py`).
4. **Function names** listed in each module's TODO. If you rename one, tell the group.
5. **Conflicting re-import** (same date+product but a different number): e.g. reject.
6. **Final-day orders**: charged, reported as "outstanding", not added to final stock.

## Order of work

1. **Week 1**: A: config + validation. B: tables + import. C: policies + hand-made
   example in `conftest.py`. D: `allocate()` in storage.py on hand-made dicts.
   No one needs to wait: everyone tests with small hand-made data.
2. **Week 2**: B: SQL summaries + mean demand. C: demand + simulation engine.
   D: connect storage to the engine (with C), start reporting. A: `main.py`.
3. **Week 3**: run `python main.py --config config/storage.toml all` end to end,
   check numbers against `checks/`, fix bugs, review each other's code.
4. **Week 4**: README with exact commands, design note, contributions, AI use, slides.

## Git rules (keep it simple)

- Everyone works on their own branch, then opens a pull request to `main`.
- The reviewer from the table above approves the PR before merging.
- Run `python -m pytest` before every PR.

## What Task A gives you (ready to use)

```python
from inventory.config import load_and_validate
from inventory.validation import validate_inputs

config = load_and_validate(Path("config/storage.toml"))
products, sales = validate_inputs(config["paths"]["products"],
                                  config["paths"]["historical_sales"],
                                  config["paths"]["output_directory"] / "validation_report.txt")
```

- **config** keys: `paths` (`products`, `historical_sales`, `database`, `output_directory`,
  all absolute `Path`s), `days`, `seed`, `currency`, `holding_cost_per_unit_per_day` (euros),
  `fixed_order_cost` (euros), `policies` → `fixed_quantity` {`threshold`, `quantity`} and
  `order_up_to` {`threshold`, `target`}, `extension`, `storage` {`capacity_units`,
  `allocation_rules`} (or `None` for core.toml), `config_path`.
- **products**: `{"P001": {"name", "category", "purchase_cost", "selling_price", "initial_stock"}}`,
  money in **integer cents** (Notebook cost = 120).
- **sales**: list of `(datetime.date, product_id, units_sold)` tuples, 720 for the sample data.
- To add your command, edit the `TODO` in `main.py`. `validate` already runs first every time.

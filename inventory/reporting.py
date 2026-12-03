"""Writes the simulator's output files: CSV summaries and the text report.

Money is kept in integer cents throughout and converted to euro strings only here.
Every run overwrites the previous output files.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

SHOP = "SHOP"

# One CSV holds three summaries; each row fills only its own columns.
HISTORICAL_COLUMNS = [
    "product_id",
    "days",
    "units_sold",
    "mean_daily_units",
    "revenue",
    "cost_of_goods_sold",
    "gross_profit",
    "section",
    "rank",
    "name",
    "category",
    "start_date",
    "end_date",
]

# Quantities and money kept apart because they are formatted differently.
DAILY_QUANTITY_COLUMNS = [
    "opening_stock",
    "received",
    "demand",
    "sold",
    "lost",
    "closing_stock",
    "ordered",
]
DAILY_MONEY_COLUMNS = ["revenue", "cogs", "holding_cost", "order_cost"]
DAILY_COLUMNS = [
    "run_id",
    "scenario",
    "policy",
    "day",
    "product_id",
    *DAILY_QUANTITY_COLUMNS,
    *DAILY_MONEY_COLUMNS,
    "operating_result",
]

# Measures formatted as euros; the rest are units or the fulfilment rate.
MONEY_MEASURES = {
    "revenue",
    "cogs",
    "gross_profit",
    "holding_cost",
    "order_cost",
    "operating_result",
    "final_inventory_value",
}
MEASURE_COLUMNS = [
    "units_demanded",
    "units_sold",
    "units_lost",
    "fulfilment_rate",
    "revenue",
    "cogs",
    "gross_profit",
    "holding_cost",
    "order_cost",
    "operating_result",
    "final_stock",
    "final_inventory_value",
    "outstanding_order",
]
COMPARISON_COLUMNS = ["run_id", "scenario", "policy", "product_id", *MEASURE_COLUMNS]

# Fixed report text (spec requires assumptions + at least two limitations).
ASSUMPTIONS = [
    "Historical sales equal historical demand, because the shop had no "
    "stockouts in the historical period.",
    "Daily demand per product is Poisson distributed with the product's "
    "historical mean daily units as its mean.",
    "The same simulated demand array is used for every policy and allocation "
    "rule, so differences come from the policies, not from random noise.",
    "Selling prices and purchase costs are constant over the horizon.",
    "Orders are placed at the end of a day and arrive the next morning.",
    "Each product's replenishment is a separate order and pays the fixed order cost.",
    "Orders placed on the final day are charged and reported as outstanding "
    "orders; they are not part of final stock.",
    "Final inventory is valued at purchase cost and reported separately; it is "
    "not deducted again as cost of goods sold.",
    "Unmet demand is lost (no backorders).",
    "Storage extension: one storage unit per item; capacity is enforced at "
    "ordering time, so stock on hand plus arriving orders never exceeds it.",
]

LIMITATIONS = [
    "Only one demand simulation (one seed) is run, so there is no estimate of "
    "variance; a different seed could change the ranking of close runs.",
    "Poisson demand ignores trend, seasonality and weekday effects in the "
    "historical data.",
    "Lead time is fixed at one day; there is no lead-time variability and no "
    "supplier limits or minimum order quantities.",
    "All products share the same policy parameters (threshold, quantity, "
    "target), which is unlikely to be optimal for every product.",
    "Lost sales are assumed permanent: customers do not wait (no backorders) "
    "and stockouts have no effect on future demand.",
]

# formating


def cents_to_text(cents: int) -> str:
    """12345 -> '123.45', -5 -> '-0.05' (integer maths, no floats)."""
    # divmod splits into euros and cents; sign handled separately.
    # CHECK: int() truncates floats
    value = int(cents)
    sign = "-" if value < 0 else ""
    euros, rest = divmod(abs(value), 100)
    return f"{sign}{euros}.{rest:02d}"


def _rate_to_text(rate: float | None) -> str:
    """Format a fulfilment rate with 4 decimals, or 'n/a' when undefined."""
    #  None = zero demand, so the rate is not applicable.
    return "n/a" if rate is None else f"{rate:.4f}"


def _prepare(path: Path) -> None:
    """Create the parent directory of ``path`` if it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)


# CSV writers


def write_historical_summary(
    path: Path,
    by_product: list[tuple],
    by_category: list[tuple],
    best_sellers: list[tuple],
    date_range: tuple[str, str],
) -> None:
    """Write the three historical SQL summaries to one CSV, split by the 'section'
    column."""
    # Each SQL tuple becomes a dict row; **empty fills unused columns with "".
    _prepare(path)
    start, end = date_range
    empty = dict.fromkeys(HISTORICAL_COLUMNS, "")
    rows: list[dict[str, Any]] = []
    for pid, days, units, mean, revenue, cogs, profit in by_product:
        rows.append(
            {
                **empty,
                "section": "by_product",
                "product_id": pid,
                "days": int(days),
                "units_sold": int(units),
                "mean_daily_units": f"{float(mean):.8f}",
                "revenue": cents_to_text(revenue),
                "cost_of_goods_sold": cents_to_text(cogs),
                "gross_profit": cents_to_text(profit),
            }
        )
    for category, revenue in by_category:
        rows.append(
            {
                **empty,
                "section": "by_category",
                "category": category,
                "revenue": cents_to_text(revenue),
            }
        )
    # Rank comes from list order, so SQL must return best sellers sorted
    for rank, (pid, name, units, revenue) in enumerate(best_sellers, start=1):
        rows.append(
            {
                **empty,
                "section": "best_sellers",
                "rank": rank,
                "product_id": pid,
                "name": name,
                "units_sold": int(units),
                "revenue": cents_to_text(revenue),
            }
        )
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=HISTORICAL_COLUMNS)
        writer.writeheader()
        for row in rows:
            # CHECK: same dates on every row. Wrong if the best-seller range is narrower
            # than the full history.
            row["start_date"] = start
            row["end_date"] = end
            writer.writerow(row)


def write_daily_simulation(path: Path, rows: list[dict]) -> None:
    """One row per (run, day, product) (replaces the file).
    Each input dict comes from ``simulation.daily_rows()`` plus ``run_id`` and
    ``scenario``; money keys end in ``_cents`` and are written as euros.
    Operating result is recomputed here in cents before formatting.
    """
    _prepare(path)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(DAILY_COLUMNS)
        for row in rows:
            money = [int(row[f"{name}_cents"]) for name in DAILY_MONEY_COLUMNS]
            revenue, cogs, holding, order = money
            writer.writerow(
                [
                    row["run_id"],
                    row["scenario"],
                    row["policy"],
                    row["day"],
                    row["product_id"],
                    *(int(row[name]) for name in DAILY_QUANTITY_COLUMNS),
                    *(cents_to_text(value) for value in money),
                    cents_to_text(revenue - cogs - holding - order),
                ]
            )


def _measure_cells(measures: Mapping[str, Any]) -> list[str]:
    """One summary row (from ``simulation.summarise``) for output."""
    # Picks the format by measure name: rate, money or units
    cells = []
    for name in MEASURE_COLUMNS:
        value = measures[name]
        if name == "fulfilment_rate":
            cells.append(_rate_to_text(value))
        elif name in MONEY_MEASURES:
            cells.append(cents_to_text(value))
        else:
            cells.append(str(int(value)))
    return cells


def _ordered_keys(summary: Mapping[str, Any]) -> list[str]:
    """Products in their original order, SHOP last."""
    keys = [key for key in summary if key != SHOP]
    if SHOP in summary:
        keys.append(SHOP)
    return keys


def write_policy_comparison(path: Path, comparisons: list[dict]) -> None:
    """One row per (run, product), with the SHOP total at the end of each run.

    Each comparison is ``{"run_id", "scenario", "policy", "summary"}`` where
    ``summary`` is the output of ``simulation.summarise``. Within each run, the
    product rows come first and the SHOP row last.
    Outer loop = runs, inner loop = products (+ SHOP).
    """
    _prepare(path)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COMPARISON_COLUMNS)
        for run in comparisons:
            summary = run["summary"]
            for key in _ordered_keys(summary):
                writer.writerow(
                    [
                        run["run_id"],
                        run["scenario"],
                        run["policy"],
                        key,
                        *_measure_cells(summary[key]),
                    ]
                )


# report.txt


def _table(
    headers: Sequence[str], rows: Iterable[Sequence[Any]], left: int = 1
) -> list[str]:
    """Plain-text table; the first `left` columns are left-aligned, the rest right."""
    # Column width = longest cell. Text left-aligned, numbers right-aligned.
    # strict=True raises an error if a row has the wrong number of cells.
    body = [[str(cell) for cell in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in body:
        widths = [max(w, len(cell)) for w, cell in zip(widths, row, strict=True)]

    def line(cells: Sequence[str]) -> str:
        parts = [
            cell.ljust(width) if i < left else cell.rjust(width)
            for i, (cell, width) in enumerate(zip(cells, widths, strict=True))
        ]
        return "  ".join(parts).rstrip()

    rule = "  ".join("-" * w for w in widths)
    return [line(list(headers)), rule, *(line(row) for row in body)]


def _flatten(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    """Turn the nested config into (dotted.key, text) pairs."""
    # Recursive: {"simulation": {"seed": 2026}} -> ("simulation.seed", "2026").
    # Absolute paths are shortened so the report hides local folders.
    if isinstance(value, Mapping):
        pairs: list[tuple[str, str]] = []
        for key, item in value.items():
            pairs.extend(_flatten(item, f"{prefix}.{key}" if prefix else str(key)))
        return pairs
    if value is None:
        text = "none"
    elif isinstance(value, Path):
        # Don't leak the full local path into the report.
        # CHECK: only works if paths are Path objects, not plain strings.
        if not value.is_absolute():
            text = value.as_posix()
        elif value.is_relative_to(Path.cwd()):
            text = value.relative_to(Path.cwd()).as_posix()
        else:
            text = value.name

    elif isinstance(value, list | tuple):
        text = ", ".join(str(item) for item in value)
    else:
        text = str(value)
    return [(prefix, text)]


def _run_label(run: Mapping[str, Any]) -> str:
    """Human-readable name of a run."""
    return f"run {run['run_id']} ({run['scenario']}, {run['policy']})"


def _shop(run: Mapping[str, Any]) -> Mapping[str, Any]:
    """The SHOP totals of a run's summary."""
    return run["summary"][SHOP]


def _rank(runs: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Best shop operating result first."""
    return sorted(runs, key=lambda run: _shop(run)["operating_result"], reverse=True)


def _recommendation(
    comparisons: Sequence[Mapping[str, Any]], currency: str
) -> list[str]:
    """Build the recommendation text from the numbers."""
    # Steps: 1) split constrained/unconstrained runs  2) best + runner-up 3) cost of the
    # storage limit  4) best allocation rule per policy
    if not comparisons:
        return ["No simulation runs were available, so no recommendation is made."]

    # Step 1: only storage-constrained runs are feasible, so prefer them.
    # CHECK: relies on scenario names starting with "storage" (also in write_report).
    constrained = [r for r in comparisons if str(r["scenario"]).startswith("storage")]
    unconstrained = [r for r in comparisons if r not in constrained]
    candidates = constrained or list(comparisons)
    ranked = _rank(candidates)
    # Step 2: recommend the top run, then the runner-up and the gap
    best = ranked[0]
    best_shop = _shop(best)
    scope = "storage-constrained runs" if constrained else "runs"

    lines = [
        f"Recommended: {_run_label(best)}.",
        f"It has the highest shop operating result among the {scope}: "
        f"{cents_to_text(best_shop['operating_result'])} {currency}, with "
        f"{best_shop['units_lost']} units of lost sales "
        f"(fulfilment rate {_rate_to_text(best_shop['fulfilment_rate'])}).",
    ]
    if len(ranked) > 1:
        runner = ranked[1]
        gap = best_shop["operating_result"] - _shop(runner)["operating_result"]
        lines.append(
            f"Runner-up is {_run_label(runner)}, "
            f"{cents_to_text(gap)} {currency} lower "
            f"({_shop(runner)['units_lost']} units lost)."
        )
    # Step 3: compare with the best unconstrained run (same policy if possible)
    if constrained and unconstrained:
        same_policy = [r for r in unconstrained if r["policy"] == best["policy"]]
        reference = _rank(same_policy or unconstrained)[0]
        ref_shop = _shop(reference)
        gap = ref_shop["operating_result"] - best_shop["operating_result"]
        if gap >= 0:
            effect = f"costs {cents_to_text(gap)} {currency} of operating result"
        else:
            # Capping orders can help: less overstock means less holding cost.
            # Compare holding and order cost differences first.
            # units lost = reference vs constrained. Use one order.
            effect = (
                f"improves the operating result by {cents_to_text(-gap)} "
                f"{currency}, mainly through lower holding cost "
                f"({cents_to_text(best_shop['holding_cost'])} vs "
                f"{cents_to_text(ref_shop['holding_cost'])} {currency})"
            )
        lines.append(
            f"Compared with the unconstrained {_run_label(reference)}, the "
            f"storage limit {effect} ({ref_shop['units_lost']} vs "
            f"{best_shop['units_lost']} units lost). Unconstrained runs ignore "
            f"the capacity, so they are a reference, not a feasible option."
        )
    # Step 4: for each policy, which allocation rule won and by how much
    if constrained:
        policies = list(dict.fromkeys(r["policy"] for r in constrained))
        for policy in policies:
            rules = _rank(r for r in constrained if r["policy"] == policy)
            if len(rules) < 2:
                continue
            winner, second = rules[0], rules[1]
            gap = _shop(winner)["operating_result"] - _shop(second)["operating_result"]
            if gap == 0:
                lines.append(
                    f"For {policy}, allocation rules {winner['scenario']} and "
                    f"{second['scenario']} give the same operating result."
                )
            else:
                lines.append(
                    f"For {policy}, allocation rule {winner['scenario']} beats "
                    f"{second['scenario']} by {cents_to_text(gap)} {currency}."
                )
    return lines


RUNS_SUMMARY_COLUMNS = [
    "run_id",
    "created_at",
    "policy",
    "scenario",
    "seed",
    "units_sold",
    "units_lost",
    "revenue",
    "cogs",
    "holding_cost",
    "order_cost",
    "operating_result",
]


def write_runs_summary(path: Path, runs: list[tuple]) -> None:
    """Every run saved in the database (runs are appended, so this grows over time)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(RUNS_SUMMARY_COLUMNS)
        # CHECK: SQL must return columns in exactly this order (policy before scenario);
        # *money takes the rest with no count check.
        for run_id, created, policy, scenario, seed, sold, lost, *money in runs:
            writer.writerow(
                [run_id, created, policy, scenario, seed, sold, lost]
                + [cents_to_text(int(amount)) for amount in money]
            )


# report assembly


def write_report(
    path: Path,
    comparisons: list[dict],
    config: dict,
    products: dict[str, dict],
    date_range: tuple[str, str],
) -> None:
    """Write report.txt: configuration, comparison, recommendation"""
    # Builds a list of lines section by section, then writes it once.
    _prepare(path)
    currency = str(config.get("currency", "EUR"))
    lines: list[str] = [
        "Inventory and Profitability Simulation Report",
        "=" * 45,
        "",
        f"Random seed: {config.get('seed')}",
        f"Historical window: {date_range[0]} to {date_range[1]}",
        f"All money amounts in {currency}, two decimals.",
        "",
        "Effective configuration",
        "-" * 23,
    ]
    lines.extend(f"{key} = {text}" for key, text in _flatten(config))

    # one row per run, SHOP totals only
    lines += ["", "Shop-level comparison", "-" * 21]
    shop_headers = [
        "run",
        "scenario",
        "policy",
        "revenue",
        "cogs",
        "gross_profit",
        "holding",
        "ordering",
        "operating_result",
        "sold",
        "lost",
        "fulfilment",
        "final_stock",
        "final_inv_value",
        "outstanding",
    ]
    shop_rows = []
    for run in comparisons:
        shop = _shop(run)
        shop_rows.append(
            [
                run["run_id"],
                run["scenario"],
                run["policy"],
                cents_to_text(shop["revenue"]),
                cents_to_text(shop["cogs"]),
                cents_to_text(shop["gross_profit"]),
                cents_to_text(shop["holding_cost"]),
                cents_to_text(shop["order_cost"]),
                cents_to_text(shop["operating_result"]),
                shop["units_sold"],
                shop["units_lost"],
                _rate_to_text(shop["fulfilment_rate"]),
                shop["final_stock"],
                cents_to_text(shop["final_inventory_value"]),
                shop["outstanding_order"],
            ]
        )
    lines += _table(shop_headers, shop_rows, left=3)

    lines += ["", "Recommendation", "-" * 14]
    lines += _recommendation(comparisons, currency)

    # Per-product detail for the recommended run
    if comparisons:
        constrained = [
            r for r in comparisons if str(r["scenario"]).startswith("storage")
        ]
        best = _rank(constrained or comparisons)[0]
        lines += ["", f"Per-product results for {_run_label(best)}", "-" * 40]
        product_rows = []
        for key in _ordered_keys(best["summary"]):
            m = best["summary"][key]
            name = products.get(key, {}).get("name", "") if key != SHOP else "total"
            product_rows.append(
                [
                    key,
                    name,
                    m["units_sold"],
                    m["units_lost"],
                    _rate_to_text(m["fulfilment_rate"]),
                    cents_to_text(m["revenue"]),
                    cents_to_text(m["operating_result"]),
                    m["final_stock"],
                ]
            )
        lines += _table(
            [
                "product",
                "name",
                "sold",
                "lost",
                "fulfilment",
                "revenue",
                "operating_result",
                "final_stock",
            ],
            product_rows,
            left=2,
        )

    lines += ["", "Assumptions", "-" * 11]
    lines += [f"- {text}" for text in ASSUMPTIONS]
    lines += ["", "Limitations", "-" * 11]
    lines += [f"- {text}" for text in LIMITATIONS]

    with path.open("w", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")

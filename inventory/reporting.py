"""Write the simulator's output files (CSV summaries and the plain-text report).

All files are written with the standard-library ``csv`` module (or plain text),
UTF-8 encoded, opened with ``newline=""`` for CSV. Running the program again
REPLACES every output file; nothing is appended. Parent directories are created
when missing.

Units and rounding
------------------
* Money is held as integer cents everywhere in the program. It is converted to
  text only here, with exact integer arithmetic (no floats), as euros with two
  decimals, e.g. ``12345`` -> ``"123.45"``, ``-5`` -> ``"-0.05"``.
* Fulfilment rates (units sold / units demanded) are written with 4 decimals,
  or ``n/a`` when demand was zero.
* Mean daily units are written with 8 decimals.
* Dates are ISO 8601 text (``YYYY-MM-DD``).

historical_summary.csv
----------------------
One file holding three SQL summaries. The column ``section`` says which
summary a row belongs to; columns that do not apply to a section are empty::

    product_id,days,units_sold,mean_daily_units,revenue,cost_of_goods_sold,
    gross_profit,section,rank,name,category,start_date,end_date

The first seven columns are exactly those of
``checks/expected_historical_by_product.csv``, so each ``by_product`` row
starts with the expected check line; filter on ``section`` to separate the
summaries.

* ``by_product``   - product_id, days, units_sold, mean_daily_units, revenue,
  cost_of_goods_sold, gross_profit (same columns and formatting as
  ``checks/expected_historical_by_product.csv``).
* ``by_category``  - category, revenue (sorted by revenue, highest first).
* ``best_sellers`` - rank (1 = most units), product_id, name, units_sold,
  revenue.

``start_date``/``end_date`` hold the historical window on every row.

daily_simulation.csv
--------------------
One row per (run, day, product)::

    run_id,scenario,policy,day,product_id,opening_stock,received,demand,sold,
    lost,closing_stock,ordered,revenue,cogs,holding_cost,order_cost,
    operating_result

Quantities are units; money columns are euros with 2 decimals.
``operating_result = revenue - cogs - holding_cost - order_cost`` for that row.
``day`` starts at 1. ``ordered`` is placed at the end of the day and arrives
the next morning (``received``).

policy_comparison.csv
---------------------
One row per (run, product); for every run the per-product rows come first,
in the order of the summary, followed by the shop total (``product_id`` =
``SHOP``)::

    run_id,scenario,policy,product_id,units_demanded,units_sold,units_lost,
    fulfilment_rate,revenue,cogs,gross_profit,holding_cost,order_cost,
    operating_result,final_stock,final_inventory_value,outstanding_order

``final_inventory_value`` is unsold stock at purchase cost, reported separately
(not deducted as cost of goods sold). ``outstanding_order`` is the quantity
ordered on the final day: its order cost is charged, but it is not part of
``final_stock``.

report.txt
----------
Plain text: configuration and seed, historical window, shop-level comparison
of all runs, per-product table for the best run, a recommendation computed
from the numbers, assumptions and limitations.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

SHOP = "SHOP"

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


def cents_to_text(cents: int) -> str:
    """Format integer cents as euros with two decimals using integer arithmetic.

    >>> cents_to_text(12345)
    '123.45'
    >>> cents_to_text(-5)
    '-0.05'
    """
    value = int(cents)
    sign = "-" if value < 0 else ""
    euros, rest = divmod(abs(value), 100)
    return f"{sign}{euros}.{rest:02d}"


def _rate_to_text(rate: float | None) -> str:
    """Format a fulfilment rate with 4 decimals, or 'n/a' when undefined."""
    return "n/a" if rate is None else f"{rate:.4f}"


def _prepare(path: Path) -> None:
    """Create the parent directory of ``path`` if it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)


def write_historical_summary(
    path: Path,
    by_product: list[tuple],
    by_category: list[tuple],
    best_sellers: list[tuple],
    date_range: tuple[str, str],
) -> None:
    """Write the three historical SQL summaries to one CSV (replaces the file).

    Args:
        path: Output file (historical_summary.csv).
        by_product: Rows ``(product_id, days, units_sold, mean_daily_units,
            revenue_cents, cogs_cents, gross_profit_cents)``.
        by_category: Rows ``(category, revenue_cents)``.
        best_sellers: Rows ``(product_id, name, units_sold, revenue_cents)``,
            already sorted best first.
        date_range: ``(start_date, end_date)`` of the historical window.
    """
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
            row["start_date"] = start
            row["end_date"] = end
            writer.writerow(row)


def write_daily_simulation(path: Path, rows: list[dict]) -> None:
    """Write one CSV row per (run, day, product) (replaces the file).

    Each input dict comes from ``simulation.daily_rows()`` plus ``run_id`` and
    ``scenario``; money keys end in ``_cents`` and are written as euros.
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
    """Format one summary row (from ``simulation.summarise``) for output."""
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
    """Product keys in summary order, with SHOP moved to the end."""
    keys = [key for key in summary if key != SHOP]
    if SHOP in summary:
        keys.append(SHOP)
    return keys


def write_policy_comparison(path: Path, comparisons: list[dict]) -> None:
    """Write aggregate measures per (run, product) plus SHOP totals (replaces).

    Each comparison is ``{"run_id", "scenario", "policy", "summary"}`` where
    ``summary`` is the output of ``simulation.summarise``. Within each run the
    product rows come first and the SHOP row last.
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


# --------------------------------------------------------------------------
# report.txt helpers
# --------------------------------------------------------------------------


def _table(
    headers: Sequence[str], rows: Iterable[Sequence[Any]], left: int = 1
) -> list[str]:
    """Render a plain-text table: the first ``left`` columns left-aligned."""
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
    """Flatten nested config dicts into ``(dotted.key, text)`` pairs."""
    if isinstance(value, Mapping):
        pairs: list[tuple[str, str]] = []
        for key, item in value.items():
            pairs.extend(_flatten(item, f"{prefix}.{key}" if prefix else str(key)))
        return pairs
    if value is None:
        text = "none"
    elif isinstance(value, Path):
        # Relative to the working directory when possible, so the report
        # does not depend on (or reveal) where the project folder lives.
        if not value.is_absolute():
            text = str(value)
        elif value.is_relative_to(Path.cwd()):
            text = str(value.relative_to(Path.cwd()))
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
    """Runs sorted by SHOP operating result, highest first (stable on ties)."""
    return sorted(runs, key=lambda run: _shop(run)["operating_result"], reverse=True)


def _recommendation(
    comparisons: Sequence[Mapping[str, Any]], currency: str
) -> list[str]:
    """Build the recommendation text from the numbers (never hard-coded)."""
    if not comparisons:
        return ["No simulation runs were available, so no recommendation is made."]

    constrained = [r for r in comparisons if str(r["scenario"]).startswith("storage")]
    unconstrained = [r for r in comparisons if r not in constrained]
    candidates = constrained or list(comparisons)
    ranked = _rank(candidates)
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
    if constrained and unconstrained:
        same_policy = [r for r in unconstrained if r["policy"] == best["policy"]]
        reference = _rank(same_policy or unconstrained)[0]
        ref_shop = _shop(reference)
        gap = ref_shop["operating_result"] - best_shop["operating_result"]
        if gap >= 0:
            effect = f"costs {cents_to_text(gap)} {currency} of operating result"
        else:
            # Capping orders can help: less overstock means less holding cost.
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
    """Write simulation_runs_summary.csv from database.simulation_runs_summary.

    One row per run saved in the database (all runs ever saved, because runs
    are appended); money columns in euros with 2 decimals.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(RUNS_SUMMARY_COLUMNS)
        for run_id, created, policy, scenario, seed, sold, lost, *money in runs:
            writer.writerow(
                [run_id, created, policy, scenario, seed, sold, lost]
                + [cents_to_text(int(amount)) for amount in money]
            )


def write_report(
    path: Path,
    comparisons: list[dict],
    config: dict,
    products: dict[str, dict],
    date_range: tuple[str, str],
) -> None:
    """Write report.txt: configuration, comparison, recommendation (replaces).

    Args:
        path: Output file (report.txt).
        comparisons: ``{"run_id", "scenario", "policy", "summary"}`` per run.
        config: Validated configuration from ``config.load_and_validate``.
        products: product_id -> product record (needs ``name``).
        date_range: ``(start_date, end_date)`` of the historical data.
    """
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

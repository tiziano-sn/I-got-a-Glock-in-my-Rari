# AI-use statement

## How we used AI tools
- **Claude Code** was used to divide the work among the group members based on an already existing structure that we created.
- It helped implement the integration and output code (`inventory/pipeline.py`, the
  remaining `main.py` commands, `inventory/reporting.py`, and the adapter that connects
  `storage.allocate()` to the engine), and drafted the README, this documentation and
  some tests.
- It was also used to write the settings for the automatic code checks in
  `pyproject.toml`: the ruff settings (style and common-bug checks) and the mypy
  settings (type checks). This is separate from the unit tests.
- We did not accept the output unchecked. We ran the full test suite
  (`python -m pytest`), ran `python main.py --config config/storage.toml all`, and
  compared the historical figures with `checks/expected_historical_by_product.csv`.
  We also read the generated code so that every member can explain it without AI in
  the oral exam.
- We used ai to help us use github for the members that had never touched it before, it polished the code and helped with debugging.

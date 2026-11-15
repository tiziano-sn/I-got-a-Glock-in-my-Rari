"""Command-line entry point. The ONLY file that prints to the user.
                                         OWNER: Person A (everyone adds a command)
Planned usage (put the final version in README.md):

    python main.py --config config/storage.toml validate
    python main.py --config config/storage.toml import
    python main.py --config config/storage.toml summary
    python main.py --config config/storage.toml simulate
    python main.py --config config/storage.toml all        <- full demo

TODO
[ ] argparse with --config and one sub-command (see load.py for argparse)
[ ] each command only calls functions from the inventory/ modules
[ ] catch ConfigError / ValidationError / sqlite3.Error / OSError,
    print a clear message and return exit code 1 (never hide errors)
"""

"""Keep pytest temporary files strictly inside this experiment."""
from pathlib import Path
from time import time_ns

from experiments.trials.overlap_resolution.common import HERE, safe_output


def pytest_configure(config):
    # A short basename matters on Windows when tmp_path appends test names.
    target = Path(config.option.basetemp) if config.option.basetemp else HERE / ".cache" / f"t{time_ns() % 0x1000000:06x}"
    target = safe_output(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    config.option.basetemp = str(target)

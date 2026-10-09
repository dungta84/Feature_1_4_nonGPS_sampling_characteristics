"""Isolate GEOS Hausdorff cost; empirical evidence, not an asymptotic proof."""
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
import time

import numpy as np
import shapely
from shapely.geometry import Polygon

OUT = Path(__file__).resolve().parent
ROWS = []
if (OUT / "metrics/hausdorff_scaling.json").exists():
    raise FileExistsError("refusing to overwrite existing probe")
for n in (128, 256, 512, 1024, 2048, 4096, 8192):
    angles = np.arange(n, dtype=float) * (2 * np.pi / n)
    boundary = Polygon(np.column_stack((np.cos(angles), np.sin(angles)))).exterior
    boundary.hausdorff_distance(boundary)
    samples = []
    for _ in range(7):
        start = time.perf_counter_ns()
        distance = boundary.hausdorff_distance(boundary)
        samples.append((time.perf_counter_ns() - start) / 1e6)
        if distance != 0:
            raise RuntimeError("identical boundaries should have zero distance")
    median = statistics.median(samples)
    ROWS.append(dict(n=n, samples_ms=samples, median_ms=median,
                     doubling_ratio=median / ROWS[-1]["median_ms"] if ROWS else None,
                     ms_per_n_squared=median / (n * n), distance=distance))
    print(f"n={n}: median {median:.6f} ms; doubling {ROWS[-1]['doubling_ratio']}", flush=True)
(OUT / "metrics").mkdir(exist_ok=True)
summary = dict(generated_at_utc=datetime.now(timezone.utc).isoformat(),
               scope="Only boundary.hausdorff_distance(boundary); polygon construction excluded",
               source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               python=platform.python_version(), shapely=shapely.__version__,
               geos=shapely.geos_version_string, warmups=1, samples=7,
               caveat="Finite timings illustrate source analysis; they do not prove Big-O.", rows=ROWS)
(OUT / "metrics/hausdorff_scaling.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
with (OUT / "metrics/hausdorff_scaling.csv").open("x", encoding="utf-8", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=[key for key in ROWS[0] if key != "samples_ms"])
    writer.writeheader()
    writer.writerows({key: value for key, value in row.items() if key != "samples_ms"} for row in ROWS)

"""Run the repository regression suite with every test artifact under experiments."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]


def main():
    interpreter = ROOT / ".venv312/Scripts/python.exe"
    if not interpreter.is_file():
        raise FileNotFoundError(f"Verified interpreter not found: {interpreter}")
    options = sys.argv[1:]
    if options[:1] == ["--"]:
        options = options[1:]
    # Keep deeply nested CLI test output below the Windows path-length limit.
    run = ROOT / "experiments/regression/runs" / ("run_" + uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    for directory in ("logs", "metrics"):
        (run / directory).mkdir()
    command = [str(interpreter), "-B", "-m", "pytest", "-v", *options,
               "--basetemp=" + str(run / "tmp"),
               "--junitxml=" + str(run / "metrics/pytest.xml"),
               "-o", "cache_dir=" + str(run / "cache")]
    evidence = dict(started_at_utc=datetime.now(timezone.utc).isoformat(),
                    run=run.relative_to(ROOT).as_posix(), command=command, cwd=str(ROOT))
    print(f"Test output: {run.relative_to(ROOT).as_posix()}", flush=True)
    with (run / "logs/pytest.log").open("x", encoding="utf-8") as log:
        result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    evidence.update(exit_code=result.returncode, finished_at_utc=datetime.now(timezone.utc).isoformat())
    xml = run / "metrics/pytest.xml"
    if xml.is_file():
        suites = list(ET.parse(xml).getroot().iter("testsuite"))
        evidence["regression"] = {key: sum(int(s.attrib.get(key, "0")) for s in suites)
                                  for key in ("tests", "failures", "errors", "skipped")}
    (run / "metrics/execution.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    lines = (run / "logs/pytest.log").read_text(encoding="utf-8", errors="replace").splitlines()
    print("\n".join(lines[-50:] if result.returncode else lines[-3:]), flush=True)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())

"""Isolated focused/regression tests, with every test artifact in this study."""
import argparse
import os
import subprocess
import time
import xml.etree.ElementTree as ET

from .artifacts import ROOT, STUDY, fresh_directory, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regression", action="store_true", help="Also run the repository's existing tests/")
    args = parser.parse_args()
    run = fresh_directory(STUDY / "outputs", "regression" if args.regression else "tests")
    print(f"TEST_RUN={run}", flush=True)
    interpreter = ROOT / ".venv312/Scripts/python.exe"
    targets = [str(STUDY / "tests")]
    if args.regression:
        targets.insert(0, str(ROOT / "tests"))
    command = [str(interpreter), "-B", "-m", "pytest", "-v", *targets,
               "--basetemp=" + str(run / "tmp"), "--junitxml=" + str(run / "pytest.xml"),
               "-o", "cache_dir=" + str(run / "pytest_cache")]
    env = os.environ.copy()
    env["MPLCONFIGDIR"] = str(run / "matplotlib_cache")
    started = time.perf_counter()
    with (run / "pytest.log").open("x", encoding="utf-8") as log:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    report = {"command": command, "returncode": result.returncode,
              "elapsed_seconds": time.perf_counter() - started,
              "TEMP_TMP_and_import_paths_unchanged": True}
    xml = run / "pytest.xml"
    if xml.exists():
        suites = list(ET.parse(xml).getroot().iter("testsuite"))
        report["tests"] = {k: sum(int(s.attrib.get(k, 0)) for s in suites)
                           for k in ("tests", "failures", "errors", "skipped")}
    write_json(run / "execution.json", report)
    print((run / "pytest.log").read_text(encoding="utf-8")[-6500:])
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())

"""List phase contracts or execute an explicitly selected legacy experiment task."""
import argparse
import json
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main(argv=None):
    registry = json.loads((HERE / "phases.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="show phases and available baseline tasks")
    parser.add_argument("--phase", type=int, choices=range(1, 9))
    parser.add_argument("--task", help="legacy baseline task from phases.json")
    parser.add_argument("arguments", nargs=argparse.REMAINDER, help="script arguments after --")
    args = parser.parse_args(argv)
    if args.list:
        for phase in registry["phases"]:
            tasks = ", ".join(phase["tasks"]) or "no standalone baseline task"
            print(f"{phase['id']:02d} {phase['folder']}: {tasks}")
        print("Registry includes reusable phase tools and explicitly labelled legacy experiments; full localization compliance is not established.")
        return 0
    if args.phase is None:
        parser.error("choose --list or --phase")
    phase = next(p for p in registry["phases"] if p["id"] == args.phase)
    if args.task not in phase["tasks"]:
        available = ", ".join(phase["tasks"]) or "none; see this phase's docs/CONTRACT.md"
        parser.error(f"choose an available legacy --task: {available}")
    script = (HERE / phase["tasks"][args.task]).resolve(strict=True)
    if not (script.is_relative_to(HERE) or script.is_relative_to(ROOT / "core")):
        raise ValueError("experiment script is outside Algorithm 1 phase folders")
    interpreter = ROOT / ".venv312/Scripts/python.exe"
    if not interpreter.is_file():
        raise FileNotFoundError(f"Verified interpreter not found: {interpreter}")
    arguments = args.arguments[1:] if args.arguments[:1] == ["--"] else args.arguments
    print(f"Phase {args.phase:02d}, task {args.task}: {script.relative_to(ROOT).as_posix()}", flush=True)
    module = ".".join(script.relative_to(ROOT).with_suffix("").parts)
    return subprocess.run([str(interpreter), "-B", "-m", module, *arguments], cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())

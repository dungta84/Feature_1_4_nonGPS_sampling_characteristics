"""Build a local Markdown index of all Algorithm 1 outputs; never edit a run."""
from pathlib import Path
import os

HERE = Path(__file__).resolve().parents[1]
if os.name == 'nt' and not str(HERE).startswith('\\\\?\\'):
    # Long descriptive run filenames otherwise silently disappear from rglob.
    HERE = Path('\\\\?\\' + str(HERE))


def main():
    lines = ["# Mục lục kết quả Algorithm 1", "", "[Hướng dẫn testing](README.md)", "",
             "Danh sách phản ánh output có trên máy; có folder không đồng nghĩa đã PASS hay tuân thủ Algorithm 1.", ""]
    count = 0
    for phase in sorted(HERE.glob("phase_*")):
        lines += [f"## {phase.name}", "", "| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |", "|---|---|---|"]
        found = False
        for kind in ("runs", "results"):
            parent = phase/kind
            if not parent.exists():
                continue
            # Some phase08 scripts group runs by experiment before the timestamp.
            for item in sorted(parent.iterdir(), reverse=True):
                if not item.is_dir():
                    continue
                children = sorted((p for p in item.glob("run_*") if p.is_dir()), reverse=True)
                runs = children if children else [item]
                for run in runs:
                    found = True
                    count += 1
                    files = sorted(p for p in run.rglob("*") if p.is_file())
                    reports = [p for p in files if p.name in ("summary.md", "README.md", "summary.json", "steps_report.json", "results.json", "results_real.json", "audit.json", "compact_sets_metrics.json")]
                    figures = [p for p in files if p.suffix.lower() == ".png"]
                    figures.sort(key=lambda p: ("comparison" not in p.name,
                                                "overview" not in p.name,
                                                not p.name.startswith("figure"), p.as_posix()))
                    def links(paths):
                        return " · ".join(f"[{p.relative_to(run).as_posix()}]({p.relative_to(HERE).as_posix()})" for p in paths)
                    folder = run.relative_to(HERE).as_posix()
                    lines.append(f"| [{run.relative_to(phase).as_posix()}]({folder}/) | {links(reports[:4]) or '-'} | {links(figures[:3]) or '-'} |")
        if not found:
            lines.append("| Chưa có output | - | - |")
        lines.append("")
    (HERE/"RUN_INDEX.md").write_text("\n".join(lines).rstrip()+"\n", encoding="utf-8")
    print(f"Indexed {count} output folders: {HERE/'RUN_INDEX.md'}")


if __name__ == "__main__":
    main()

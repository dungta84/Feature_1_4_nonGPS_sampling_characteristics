"""Build a local Markdown index of all Algorithm 1 outputs; never edit a run."""
from pathlib import Path
import os

HERE = Path(__file__).resolve().parents[1]
if os.name == 'nt' and not str(HERE).startswith('\\\\?\\'):
    # Long descriptive run filenames otherwise silently disappear from rglob.
    HERE = Path('\\\\?\\' + str(HERE))


def output_folders(parent):
    """Find runs, including legacy non-run names under results/trials."""
    if not parent.exists():
        return
    for item in sorted(parent.iterdir(), reverse=True):
        if not item.is_dir():
            continue
        if item.name == 'trials':
            yield from output_folders(item)
        elif any(p.is_file() for p in item.iterdir()) or (item/'metrics').exists():
            yield item
        else:
            yield from output_folders(item)


def main():
    lines = ["# Mục lục kết quả Algorithm 1", "", "[Hướng dẫn testing](README.md)", "",
             "[Flow đã duyệt](docs/APPROVED_FLOW.md) · [Flow manifest](APPROVED_FLOW.json)", "",
             "[Output chuẩn hiện tại](CURRENT_OUTPUTS.json) · [Lịch sử chuyển output](docs/CURRENT_OUTPUT_RELOCATION_20261019.json).",
             "Bộ descriptor đã duyệt: tau_s=80 px, R=80 px. Pixel matching/localization chuẩn: tau60/R60.",
             "Output chuẩn là artifact chính để sử dụng; không chứng nhận kết quả định vị đúng.",
             "Trials là lịch sử/thử nghiệm, không thuộc output chính.", ""]
    count = 0
    for phase in sorted(HERE.glob("[0-9][0-9]_*")):
        lines += [f"## {phase.name}", "", "| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |", "|---|---|---|"]
        runs = [p for kind in ('runs', 'results') for p in output_folders(phase/kind)]
        primary = [p for p in runs if 'trials' not in p.relative_to(phase).parts]
        trials = [p for p in runs if 'trials' in p.relative_to(phase).parts]
        if not primary:
            lines.append('| Chưa có output riêng của flow chính | - | - |')
        for group, archived in ((primary, False), (trials, True)):
            if archived and group:
                lines += ['', '<details>', f'<summary>Trials / lịch sử ({len(group)} bộ)</summary>', '',
                          '| Lượt thử | Báo cáo và metrics | Hình ảnh |', '|---|---|---|']
            for run in group:
                count += 1
                files = sorted(p for p in run.rglob('*') if p.is_file())
                reports = [p for p in files if p.name in ('summary.md', 'README.md', 'summary.json',
                           'steps_report.json', 'results.json', 'results_real.json', 'audit.json', 'compact_sets_metrics.json')]
                reports.sort(key=lambda p: (len(p.relative_to(run).parts), p.name != 'summary.md', p.as_posix()))
                figures = [p for p in files if p.suffix.lower() in ('.png', '.jpg', '.jpeg')]
                figures.sort(key=lambda p: ('overview_R80' not in p.name, 'comparison' not in p.name,
                                            'overview' not in p.name, not p.name.startswith('figure'), p.as_posix()))
                def links(paths):
                    return ' · '.join(f'[{p.relative_to(run).as_posix()}]({p.relative_to(HERE).as_posix()})' for p in paths)
                folder = run.relative_to(HERE).as_posix()
                lines.append(f'| [{run.relative_to(phase).as_posix()}]({folder}/) | {links(reports[:4]) or "-"} | {links(figures[:3]) or "-"} |')
            if archived and group:
                lines += ['', '</details>']
        lines.append("")
    (HERE/"RUN_INDEX.md").write_text("\n".join(lines).rstrip()+"\n", encoding="utf-8")
    print(f"Indexed {count} output folders: {HERE/'RUN_INDEX.md'}")


if __name__ == "__main__":
    main()

"""Render four saved segmentation region families together, without rerunning algorithms."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import hsv_to_rgb
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch
import numpy as np
from PIL import Image
from shapely.geometry import shape, box
from shapely.geometry.polygon import orient

TESTING = Path(__file__).resolve().parents[1]
ROOT = TESTING.parents[2]
RUNS = TESTING/"phase_03_compact_sets/runs/trials"
BUNDLE = RUNS/"segmentation_comparison"
OLD = BUNDLE/"sources/baseline"
HSV = BUNDLE/"sources/hsv_crowns"
AUDIT = runpy.run_path(str(TESTING.parent/"phase_03_compact_sets/code/validate_phase_01_03.py"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")


def draw(ax, rgb, rows, title, metrics):
    ax.imshow(rgb, extent=(0, 87.6, 0, 109.5), origin="upper", interpolation="nearest")
    for k, geom in rows:
        color = hsv_to_rgb([(k*.618033988749895+.1) % 1., .8, 1.])
        polygons = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        for polygon in polygons:
            polygon = orient(polygon, sign=1.)
            vertices, codes = [], []
            for ring in [polygon.exterior, *polygon.interiors]:
                points = np.asarray(ring.coords)
                vertices.extend(points)
                codes.extend([MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-2)+[MplPath.CLOSEPOLY])
            ax.add_patch(PathPatch(MplPath(vertices, codes), facecolor=(*color, .30), edgecolor="none"))
            xy = np.asarray(polygon.exterior.coords)
            ax.plot(xy[:,0], xy[:,1], color="white", lw=.55)
            for hole in polygon.interiors:
                xy = np.asarray(hole.coords)
                ax.plot(xy[:,0], xy[:,1], color="#ff75dc", lw=.65)
        p = geom.representative_point()
        t = ax.text(p.x, p.y, str(k), ha="center", va="center", color="white", fontsize=5.5)
        t.set_path_effects([pe.withStroke(linewidth=1.5, foreground="black")])
    ax.set_xlim(0,87.6); ax.set_ylim(0,109.5)
    ax.set_title(f"{title} — {metrics['K']} vùng\nMask canopy: {metrics['canopy_percent']:.2f}% ảnh | Chưa gán label: {metrics['unlabelled_pixels']} px", fontsize=13, pad=10)
    ax.axis("off")


def main():
    now = datetime.now(timezone(timedelta(hours=7)))
    run = RUNS/("run_"+now.strftime("%Y%m%d_%H%M%S_%f")+"_four_segmentations")
    run.mkdir(parents=True, exist_ok=False)
    for folder in ("figures", "metrics", "logs"):
        (run/folder).mkdir()
    rgb, metadata = AUDIT["input_metadata"]()
    old_metrics = json.loads((OLD/"metrics/audit.json").read_text())
    hsv_metadata = json.loads((HSV/"metrics/input_metadata.json").read_text())
    hsv_seg = json.loads((HSV/"metrics/segmentation_metrics.json").read_text())
    hsv_compact = json.loads((HSV/"metrics/compact_sets_metrics.json").read_text())
    assert metadata["sha256"] == old_metrics["source"]["sha256"] == hsv_metadata["sha256"]
    assert list(rgb.shape) == old_metrics["source"]["shape"]
    assert hsv_metadata["gsd_m_per_pixel"] == .1
    shutil.copy2(AUDIT["IMAGE"], run/"figures/input.jpg")
    Image.fromarray(np.rint(rgb*255).astype(np.uint8)).save(run/"figures/input_rgb.png")
    definitions = [("hsv_components", "HSV + Components", OLD/"geometry/hsv_components_C.geojson"),
                   ("hsv_crowns", "HSV + Crowns", HSV/"geometry/C_k_hsv_crowns.geojson"),
                   ("lab_components", "Lab/Otsu + Components", OLD/"geometry/lab_components_C.geojson"),
                   ("lab_crowns", "Lab/Otsu + Crowns", OLD/"geometry/lab_crowns_C.geojson")]
    outputs, measures, source_hashes = [], {}, {}
    for name, title, source in definitions:
        features = json.loads(source.read_text())["features"]
        rows = sorted((int(f["properties"]["region_id"]), shape(f["geometry"])) for f in features)
        if name == "hsv_crowns":
            canopy, labelled, after = hsv_seg["canopy_pixels"], hsv_seg["labelled_pixels"], sum(r["pixels_after"] for r in hsv_compact["regions"])
            expected_k, expected_area = hsv_compact["K"], hsv_compact["polygon_area_after_m2"]
        else:
            m = old_metrics["baseline"][name]
            canopy, labelled, after = m["clean_canopy_pixels"], m["labelled_pixels_before_separation"], m["pixels_after_separation"]
            expected_k, expected_area = m["K"], m["sum_polygon_area_m2"]
        assert len(rows) == expected_k and len(set(k for k,g in rows)) == expected_k
        assert all(g.is_valid and not g.is_empty and g.geom_type in ("Polygon","MultiPolygon") and box(0,0,87.6,109.5).buffer(1e-10).covers(g) for k,g in rows)
        assert all(not a.intersects(b) for i,(_,a) in enumerate(rows) for _,b in rows[i+1:])
        area = sum(g.area for k,g in rows)
        assert abs(area-expected_area) < 1e-8
        metrics = dict(K=expected_k, canopy_pixels=canopy, canopy_percent=100*canopy/(876*1095),
                       labelled_pixels=labelled, unlabelled_pixels=canopy-labelled,
                       before_separation_label_coverage_percent=100*labelled/canopy,
                       retained_pixels=after, retained_mask_coverage_percent=100*after/canopy,
                       separation_pixels_removed=labelled-after, polygon_area_m2=area,
                       source=source.relative_to(ROOT).as_posix())
        measures[name] = metrics
        outputs.append((rows,title,metrics))
        source_hashes[source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    fig, axes = plt.subplots(2,2,figsize=(14,18))
    fig.subplots_adjust(left=.025,right=.975,bottom=.065,top=.875,wspace=.07,hspace=.16)
    for ax,(rows,title,metrics) in zip(axes.flat,outputs):
        draw(ax,rgb,rows,title,metrics)
    fig.suptitle("SO SÁNH 4 PHƯƠNG PHÁP SEGMENTATION",fontsize=21,weight="bold",y=.975)
    fig.text(.5,.946,"Cùng ảnh input • Cùng tỷ lệ • Polygon sau tách vùng chạm nhau",ha="center",fontsize=12)
    footer="Màu: ID vùng cục bộ; trắng: biên ngoài; hồng: lỗ. IDs không tương ứng giữa các phương pháp.\nGSD 0,10 m/pixel là giả định. Counts/coverage mô tả output, không phải độ chính xác segmentation."
    fig.text(.5,.025,footer,ha="center",fontsize=10)
    fig.savefig(run/"figures/four_segmentations_comparison.png",dpi=200)
    plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(18,15))
    fig.subplots_adjust(left=.025,right=.975,bottom=.065,top=.875,wspace=.10,hspace=.15)
    axes[0,0].imshow(rgb); axes[0,0].set_title("Ảnh input gốc — 876 × 1095 RGB",fontsize=13); axes[0,0].axis("off")
    for ax,(rows,title,metrics) in zip(list(axes.flat)[1:5],outputs):
        draw(ax,rgb,rows,title,metrics)
    ax=axes[1,2]; ax.axis("off")
    table_rows=[[title.replace("Lab/Otsu","Lab"),str(m["K"]),f"{m['canopy_percent']:.2f}",str(m["unlabelled_pixels"]),str(m["separation_pixels_removed"])] for rows,title,m in outputs]
    table=ax.table(cellText=table_rows,colLabels=["Phương pháp","K","Mask %","Chưa label\n(px)","Tách bỏ\n(px)"],colWidths=[.38,.1,.15,.18,.19],cellLoc="center",bbox=[0,.50,1,.35])
    table.auto_set_font_size(False); table.set_fontsize(9)
    for (r,c),cell in table.get_celld().items():
        cell.set_linewidth(.4)
        if r==0: cell.set_facecolor("#e4ebef"); cell.set_text_props(weight="bold")
    ax.text(.02,.43,"Components: gộp theo connected component.\nCrowns: chia mask bằng watershed.\n\nHSV giữ mask lớn hơn Lab ở ảnh này.\nHai kiểu crowns còn pixel chưa có label.\nChưa có ground truth để xếp hạng độ chính xác.",va="top",fontsize=11,linespacing=1.5)
    fig.suptitle("TỔNG QUAN SEGMENTATION: INPUT VÀ 4 PHƯƠNG PHÁP",fontsize=20,weight="bold",y=.975)
    fig.text(.5,.025,footer,ha="center",fontsize=10)
    fig.savefig(run/"figures/segmentation_overview.png",dpi=200)
    plt.close(fig)
    write_json(run/"metrics/comparison_metrics.json",measures)
    write_json(run/"metrics/input_metadata.json",metadata)
    write_json(run/"metrics/provenance.json",dict(source_runs=[OLD.relative_to(ROOT).as_posix(),HSV.relative_to(ROOT).as_posix()],
               sha256=source_hashes,operation="Render saved compact-set GeoJSON only; no segmentation/GVD rerun",
               checks="Shared input hash/dimensions, K, IDs, polygon validity, domain containment, every pair disjoint, area agreement <1e-8 m2",
               command=subprocess.list2cmdline([sys.executable,"-B",*sys.argv])))
    lines=["# Four segmentation methods: report figures", "", "Rendered directly from the two requested saved runs; no algorithms rerun and no historical output modified.",
           "The plotted regions are compact sets AFTER touching-instance separation, not raw instance labels. Missing-label counts refer to BEFORE separation; separation loss is reported separately. No GVD is displayed.","",
           "| Method | K | Canopy % | Missing labels px | Separation loss px | Retained mask coverage % |",
           "|---|---:|---:|---:|---:|---:|"]
    for (name,m),(_,title,_) in zip(measures.items(),outputs):
        lines.append(f"| {title} | {m['K']} | {m['canopy_percent']:.2f} | {m['unlabelled_pixels']} | {m['separation_pixels_removed']} | {m['retained_mask_coverage_percent']:.4f} |")
    lines += ["", "Same source image SHA-256 across both runs; GSD assumed 0.10 m/pixel, no measured ground truth. IDs are local to each method. No semantic segmentation accuracy ranking is supported.",
              "", "[Four-panel comparison](figures/four_segmentations_comparison.png) | [Overview with input and measurements](figures/segmentation_overview.png) | [Input](figures/input.jpg)"]
    (run/"summary.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    (run/"logs/run_log.txt").write_text("All saved-data checks passed; rendered four saved region families.\nOUTPUT_RUN="+str(run)+"\n",encoding="utf-8")
    print("OUTPUT_RUN="+str(run),flush=True)


if __name__ == "__main__":
    main()

"""Headless scientific figures; all Matplotlib cache writes stay here."""
import os
from pathlib import Path

from .common import HERE

os.environ["MPLCONFIGDIR"] = str(HERE / ".cache/matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np


def _colors(prepared):
    ids = sorted(prepared.originals)
    palette = plt.get_cmap("turbo")(np.linspace(.05, .95, max(1, len(ids))))
    return {k:palette[i] for i,k in enumerate(ids)}


def _geometry(ax, geometries, colors, *, alpha=.4, outlines=False):
    for ident, geom in sorted(geometries.items()):
        for part in ([geom] if geom.geom_type == "Polygon" else geom.geoms):
            x, y = part.exterior.xy
            ax.fill(x, y, color=colors[ident], alpha=alpha, linewidth=0)
            if outlines:
                ax.plot(x, y, color=colors[ident], lw=.45)
            for interior in part.interiors:
                ax.fill(*interior.xy, color="white", linewidth=0)


def _axes(ax, grid):
    xmin,ymin,xmax,ymax = grid.domain.bounds
    ax.set(xlim=(xmin,xmax), ylim=(ymin,ymax), xlabel="x (m)", ylabel="y (m)")
    ax.set_aspect("equal")


def figures(prepared, labels, ambiguous, outputs, diagnostics, destination, *, algorithm, policy):
    destination = Path(destination)
    colors = _colors(prepared)
    fig, axes = plt.subplots(1, 3, figsize=(15, 6), constrained_layout=True)
    for ax, geoms, title in zip(axes, (prepared.originals, prepared.hulls, outputs),
                               ("Original canopy regions", "Before: overlapping convex hulls", "After: resolved regions")):
        _geometry(ax, geoms, colors, alpha=.6 if geoms is not prepared.hulls else .35, outlines=True)
        _axes(ax, prepared.grid); ax.set_title(title)
    fig.suptitle(f"{algorithm} | {policy} | original polygons protected")
    fig.savefig(destination / "before_after.png", dpi=130); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), constrained_layout=True)
    extent = (prepared.grid.domain.bounds[0], prepared.grid.domain.bounds[2],
              prepared.grid.domain.bounds[1], prepared.grid.domain.bounds[3])
    image = axes[0].imshow(prepared.coverage, origin="upper", extent=extent, cmap="magma", vmin=0)
    fig.colorbar(image, ax=axes[0], label="Number of covering hulls")
    axes[0].set_title("Hull multiplicity before resolution")
    axes[1].imshow(ambiguous, origin="upper", extent=extent, cmap=ListedColormap(["white", "#cf2929"]))
    axes[1].set_title("Unassigned ambiguous expansion pixels")
    for ax in axes: _axes(ax, prepared.grid)
    fig.savefig(destination / "overlap_ambiguity.png", dpi=130); plt.close(fig)
    # Close-up selects the largest connected overlap component, not a cherry-picked region.
    from scipy import ndimage as ndi
    components, count = ndi.label(prepared.coverage > 1)
    if count:
        sizes = np.bincount(components.ravel()); sizes[0] = 0
        rr, cc = np.nonzero(components == int(sizes.argmax()))
        x, y = prepared.grid.centers(rr, cc)
        pad = 5 * prepared.grid.gsd
        fig, axes = plt.subplots(1, 2, figsize=(10, 5), constrained_layout=True)
        for ax, geoms, title in zip(axes, (prepared.hulls, outputs), ("Largest overlap: before", "After")):
            _geometry(ax, geoms, colors, alpha=.5, outlines=True)
            _axes(ax, prepared.grid)
            ax.set(xlim=(x.min()-pad,x.max()+pad), ylim=(y.min()-pad,y.max()+pad), title=title)
        fig.savefig(destination / "overlap_closeup.png", dpi=150); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), constrained_layout=True)
    for ax, geoms, diagnostic, title in zip(axes, (prepared.originals, outputs),
            (diagnostics["baseline"], diagnostics["resolved"]), ("Baseline junctions", "Resolved junctions")):
        _geometry(ax, geoms, colors, alpha=.45)
        local = diagnostic["local"]["triple"]
        ties = diagnostic["exterior"]["triple"]
        if local: ax.scatter([r["x_m"] for r in local],[r["y_m"] for r in local], marker="x", c="black", s=18, label="Local triples")
        verified = [r for r in ties if r["continuous_verified"]]
        if verified: ax.scatter([r["x_m"] for r in verified],[r["y_m"] for r in verified], facecolors="none", edgecolors="red", s=18, label="Exterior tie witnesses")
        _axes(ax, prepared.grid); ax.set_title(title)
        if local or verified: ax.legend(fontsize=7)
    fig.suptitle("Approximate junction/tie diagnostics; not certified Voronoi vertices")
    fig.savefig(destination / "junctions.png", dpi=140); plt.close(fig)


def comparison_figure(rows, destination):
    primary = [r for r in rows if r["policy"] == "ambiguity_2px"]
    cases = list(dict.fromkeys(r["case"] for r in primary))
    fig, axes = plt.subplots(1, 2, figsize=(14, 5), constrained_layout=True)
    for i, method in enumerate(("multi_source_bfs", "exact_edt")):
        by_case = {r["case"]:r for r in primary if r["algorithm"] == method}
        x = np.arange(len(cases)) + (i-.5)*.35
        axes[0].bar(x, [by_case[c]["median_ms"] for c in cases], width=.35, label=method)
        axes[1].bar(x, [100*by_case[c]["hull_union_retention"] for c in cases], width=.35, label=method)
    for ax in axes:
        ax.set_xticks(np.arange(len(cases)), cases, rotation=35, ha="right", fontsize=8)
        ax.legend(fontsize=8)
    axes[0].set(ylabel="Resolution median (ms)", title="Identical inputs, two-pixel ambiguity policy")
    axes[1].set(ylabel="Hull union retained (%)", title="Original canopy loss is assessed separately", ylim=(0, 105))
    fig.savefig(Path(destination) / "runtime_area_comparison.png", dpi=140); plt.close(fig)

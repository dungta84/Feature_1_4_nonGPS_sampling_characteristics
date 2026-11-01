"""Render exact-size masks and diagnostic figures (no model inference)."""
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

RIVER = np.array([40, 145, 235], dtype=np.uint8)
TREE = np.array([40, 190, 70], dtype=np.uint8)


def label_rgb(water):
    return np.where(water[..., None], RIVER, TREE).astype(np.uint8)


def overlay(rgb, water):
    return np.clip(0.58 * rgb + 0.42 * label_rgb(water) / 255, 0, 1)


def export_figures(run, rgb, arrays):
    masks = run / "masks"
    figures = run / "figures"
    masks.mkdir()
    figures.mkdir()
    for key in ("baseline_water", "baseline_tree", "legacy_water",
                "random_walker_water", "random_walker_tree", "uncertain"):
        Image.fromarray(arrays[key].astype(np.uint8) * 255).save(masks / f"{key}.png")
    Image.fromarray(arrays["markers"]).save(masks / "automatic_markers.png")
    for name in ("baseline", "random_walker"):
        water = arrays[f"{name}_water"]
        Image.fromarray(np.where(water, 1, 2).astype(np.uint8)).save(masks / f"{name}_labels.png")
        Image.fromarray(label_rgb(water)).save(figures / f"{name}_labels.png")
        Image.fromarray(np.rint(255 * overlay(rgb, water)).astype(np.uint8)).save(figures / f"{name}_overlay.png")
    Image.fromarray(np.rint(arrays["water_probability"] * 65535).astype(np.uint16)).save(masks / "water_probability_u16.png")

    fig, axs = plt.subplots(2, 2, figsize=(12, 14), constrained_layout=True)
    entries = [(rgb, "Original RGB"), (overlay(rgb, arrays["baseline_water"]), "Lab/Otsu: non-canopy forced to river"),
               (overlay(rgb, arrays["random_walker_water"]), "Automatic-seed Random Walker"),
               (np.where(arrays["legacy_water"][..., None], RIVER / 255, rgb), "Legacy water only (RGB elsewhere)")]
    for ax, (im, title) in zip(axs.flat, entries):
        ax.imshow(im)
        ax.set_title(title)
        ax.axis("off")
    fig.legend(handles=[Patch(color=RIVER / 255, label="River"), Patch(color=TREE / 255, label="Tree")],
               loc="lower center", ncol=2)
    fig.savefig(figures / "comparison.png", dpi=140)
    plt.close(fig)

    markers = arrays["markers"]
    seed_view = rgb * 0.35
    seed_view[markers == 1] = RIVER / 255
    seed_view[markers == 2] = TREE / 255
    uncertain_view = overlay(rgb, arrays["random_walker_water"])
    uncertain_view[arrays["uncertain"]] = [1, 0.8, 0]
    fig, axs = plt.subplots(1, 3, figsize=(15, 7), constrained_layout=True)
    axs[0].imshow(seed_view)
    axs[0].set_title("Automatic seeds (dark = unlabeled)")
    p = axs[1].imshow(arrays["water_probability"], vmin=0, vmax=1, cmap="Blues")
    axs[1].set_title("Diffusion score for river (not calibrated)")
    fig.colorbar(p, ax=axs[1], shrink=0.6)
    axs[2].imshow(uncertain_view)
    axs[2].set_title("Yellow: score 0.4-0.6 (still two classes)")
    for ax in axs:
        ax.axis("off")
    fig.savefig(figures / "seeds_probability_uncertainty.png", dpi=140)
    plt.close(fig)

    # Fixed normalized boxes identify landmarks in the default Can Gio image.
    boxes = [("Grey / sparse trees", (.31, .07, .74, .46)),
             ("Mud / shoreline", (.63, .80, 1., 1.)),
             ("Dark canopy / shadows", (0., 0., .34, .30)),
             ("Boat / wake", (.58, .34, 1., .74)),
             ("Small separated trees", (.22, .78, .72, 1.))]
    h, w = rgb.shape[:2]
    fig, axs = plt.subplots(len(boxes), 3, figsize=(13, 17), constrained_layout=True)
    for row, (name, box) in enumerate(boxes):
        x0, y0, x1, y1 = [int(v * dim) for v, dim in zip(box, (w, h, w, h))]
        crop = np.s_[y0:y1, x0:x1]
        views = [rgb, label_rgb(arrays["baseline_water"]) / 255,
                 label_rgb(arrays["random_walker_water"]) / 255]
        for col, (title, view) in enumerate(zip(("RGB", "Lab/Otsu", "Random Walker"), views)):
            axs[row, col].imshow(view[crop], interpolation="nearest")
            axs[row, col].set_title(f"{name}: {title}", fontsize=10)
            axs[row, col].axis("off")
    fig.savefig(figures / "detail_comparison.png", dpi=140)
    plt.close(fig)

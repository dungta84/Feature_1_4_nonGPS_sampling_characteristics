"""Generate a plain RGB PNG query and evaluation-only crop metadata."""
import argparse
import json

from gvd_uav.image_io import generate_query


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--x0", type=int, required=True)
    ap.add_argument("--y0", type=int, required=True)
    ap.add_argument("--width", type=int, required=True)
    ap.add_argument("--height", type=int, required=True)
    ap.add_argument("--out", required=True, help="new query PNG path; JSON saved alongside")
    args = ap.parse_args(argv)
    try:
        metadata = generate_query(args.reference, args.x0, args.y0,
                                  args.width, args.height, args.out)
    except (ValueError, OSError) as exc:
        ap.error(str(exc))
    print(json.dumps(metadata, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

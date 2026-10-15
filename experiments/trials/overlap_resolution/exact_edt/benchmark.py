"""Run from the project root with python -B -m ...exact_edt.benchmark."""
from ..benchmarking import parser, run_benchmark
from .implementation import resolve


def main():
    run_benchmark("exact_edt", resolve, parser("exact_edt").parse_args())


if __name__ == "__main__":
    main()

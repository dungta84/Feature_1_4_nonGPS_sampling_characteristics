"""Run from the project root with python -B -m ...multi_source_bfs.benchmark."""
from ..benchmarking import parser, run_benchmark
from .implementation import resolve


def main():
    run_benchmark("multi_source_bfs", resolve, parser("multi_source_bfs").parse_args())


if __name__ == "__main__":
    main()

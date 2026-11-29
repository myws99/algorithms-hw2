"""Compare measured and theoretical hash-table search comparisons."""

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

from src.hash_table import HashTable
from src.linear_probing import LinearProbingHashTable


BUCKET_COUNT = 4093
LOAD_FACTORS = tuple(step / 10 for step in range(1, 10))
RANDOM_SEED = 2026

_OUTPUT_DIRECTORY = Path(__file__).resolve().parent
_CSV_PATH = _OUTPUT_DIRECTORY / "compare.csv"
_SVG_PATH = _OUTPUT_DIRECTORY / "compare.svg"


@dataclass(frozen=True)
class ExperimentResult:
    load_factor: float
    bucket_count: int
    item_count: int
    chaining_successful_average: float
    chaining_unsuccessful_average: float
    linear_successful_average: float
    linear_unsuccessful_average: float

    @property
    def actual_load_factor(self) -> float:
        return self.item_count / self.bucket_count

    @property
    def chaining_successful_theoretical(self) -> float:
        return 1 + self.load_factor / 2

    @property
    def chaining_unsuccessful_theoretical(self) -> float:
        return self.load_factor

    @property
    def linear_successful_theoretical(self) -> float:
        return 0.5 * (1 + 1 / (1 - self.load_factor))

    @property
    def linear_unsuccessful_theoretical(self) -> float:
        return 0.5 * (1 + 1 / (1 - self.load_factor) ** 2)


def _make_keys(count: int, namespace: str, rng: random.Random) -> list[str]:
    return [
        f"https://example.com/{namespace}/{rng.getrandbits(128):032x}/{index}"
        for index in range(count)
    ]


def _count_chaining_probes(
    table: HashTable[int], key: str, *, expected_present: bool
) -> int:
    bucket_index = table.hash_key(key)
    node = table._buckets[bucket_index]
    probes = 0
    found = False

    while node is not None:
        probes += 1
        if node.key == key:
            found = True
            break
        node = node.next

    _check_search_result(found, expected_present)
    return probes


def _count_linear_probes(
    table: LinearProbingHashTable[int], key: str, *, expected_present: bool
) -> int:
    probes = table.probe_indices(key)
    found = table.get(key) is not None
    _check_search_result(found, expected_present)
    return len(probes)


def _check_search_result(found: bool, expected_present: bool) -> None:
    if found != expected_present:
        outcome = "found" if found else "not found"
        expectation = "present" if expected_present else "absent"
        raise RuntimeError(f"Expected key to be {expectation}, but it was {outcome}")


def run_experiment() -> list[ExperimentResult]:
    """Measure both tables with the same keys and bucket count at each load."""
    rng = random.Random(RANDOM_SEED)
    results = []

    for load_factor in LOAD_FACTORS:
        item_count = int(load_factor * BUCKET_COUNT + 0.5)
        stored_keys = _make_keys(item_count, "stored", rng)
        missing_keys = _make_keys(item_count, "missing", rng)

        chaining_table: HashTable[int] = HashTable(BUCKET_COUNT)
        linear_table: LinearProbingHashTable[int] = LinearProbingHashTable(
            BUCKET_COUNT
        )
        for index, key in enumerate(stored_keys):
            chaining_table.put(key, index)
            linear_table.put(key, index)

        chaining_successful = sum(
            _count_chaining_probes(
                chaining_table, key, expected_present=True
            )
            for key in stored_keys
        )
        chaining_unsuccessful = sum(
            _count_chaining_probes(
                chaining_table, key, expected_present=False
            )
            for key in missing_keys
        )
        linear_successful = sum(
            _count_linear_probes(linear_table, key, expected_present=True)
            for key in stored_keys
        )
        linear_unsuccessful = sum(
            _count_linear_probes(linear_table, key, expected_present=False)
            for key in missing_keys
        )

        results.append(
            ExperimentResult(
                load_factor=load_factor,
                bucket_count=BUCKET_COUNT,
                item_count=item_count,
                chaining_successful_average=chaining_successful / item_count,
                chaining_unsuccessful_average=chaining_unsuccessful / item_count,
                linear_successful_average=linear_successful / item_count,
                linear_unsuccessful_average=linear_unsuccessful / item_count,
            )
        )

    return results


def _write_csv(results: list[ExperimentResult], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.writer(output_file, lineterminator="\n")
        writer.writerow(
            (
                "target_load_factor",
                "bucket_count",
                "item_count",
                "actual_load_factor",
                "chaining_successful_measured",
                "chaining_successful_theoretical",
                "chaining_unsuccessful_measured",
                "chaining_unsuccessful_theoretical",
                "linear_successful_measured",
                "linear_successful_theoretical",
                "linear_unsuccessful_measured",
                "linear_unsuccessful_theoretical",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.load_factor:.2f}",
                    result.bucket_count,
                    result.item_count,
                    f"{result.actual_load_factor:.6f}",
                    f"{result.chaining_successful_average:.6f}",
                    f"{result.chaining_successful_theoretical:.6f}",
                    f"{result.chaining_unsuccessful_average:.6f}",
                    f"{result.chaining_unsuccessful_theoretical:.6f}",
                    f"{result.linear_successful_average:.6f}",
                    f"{result.linear_successful_theoretical:.6f}",
                    f"{result.linear_unsuccessful_average:.6f}",
                    f"{result.linear_unsuccessful_theoretical:.6f}",
                )
            )


def _write_svg(results: list[ExperimentResult], path: Path) -> None:
    width, height = 1180, 560
    plot_left, plot_top = 85, 45
    plot_width, plot_height = 700, 430
    plot_bottom = plot_top + plot_height
    x_max = 0.9

    series = (
        (
            "Chaining successful measured",
            [result.chaining_successful_average for result in results],
            "#2563eb",
            True,
        ),
        (
            "Chaining successful theory: 1 + α/2",
            [result.chaining_successful_theoretical for result in results],
            "#2563eb",
            False,
        ),
        (
            "Chaining unsuccessful measured",
            [result.chaining_unsuccessful_average for result in results],
            "#dc2626",
            True,
        ),
        (
            "Chaining unsuccessful theory: α",
            [result.chaining_unsuccessful_theoretical for result in results],
            "#dc2626",
            False,
        ),
        (
            "Linear probing successful measured",
            [result.linear_successful_average for result in results],
            "#16a34a",
            True,
        ),
        (
            "Linear probing successful theory: 1/2(1 + 1/(1−α))",
            [result.linear_successful_theoretical for result in results],
            "#16a34a",
            False,
        ),
        (
            "Linear probing unsuccessful measured",
            [result.linear_unsuccessful_average for result in results],
            "#9333ea",
            True,
        ),
        (
            "Linear probing unsuccessful theory: 1/2(1 + 1/(1−α)^2)",
            [result.linear_unsuccessful_theoretical for result in results],
            "#9333ea",
            False,
        ),
    )
    max_value = max(max(values) for _, values, _, _ in series)
    y_max = max(1.0, math.ceil(max_value * 1.08))

    def x_position(value: float) -> float:
        return plot_left + value / x_max * plot_width

    def y_position(value: float) -> float:
        return plot_bottom - value / y_max * plot_height

    svg_lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<title>Measured and theoretical hash-table comparisons</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="12" fill="#222">',
    ]

    for tick in range(10):
        value = tick / 10
        x = x_position(value)
        svg_lines.extend(
            (
                f'<line x1="{x:.2f}" y1="{plot_top}" x2="{x:.2f}" '
                f'y2="{plot_bottom}" stroke="#e5e7eb"/>',
                f'<text x="{x:.2f}" y="{plot_bottom + 20}" text-anchor="middle">'
                f"{value:.1f}</text>",
            )
        )

    for tick in range(6):
        value = y_max * tick / 5
        y = y_position(value)
        svg_lines.extend(
            (
                f'<line x1="{plot_left}" y1="{y:.2f}" '
                f'x2="{plot_left + plot_width}" y2="{y:.2f}" stroke="#e5e7eb"/>',
                f'<text x="{plot_left - 12}" y="{y + 4:.2f}" text-anchor="end">'
                f"{value:.1f}</text>",
            )
        )

    svg_lines.extend(
        (
            f'<line x1="{plot_left}" y1="{plot_top}" x2="{plot_left}" '
            f'y2="{plot_bottom}" stroke="#222"/>',
            f'<line x1="{plot_left}" y1="{plot_bottom}" '
            f'x2="{plot_left + plot_width}" y2="{plot_bottom}" stroke="#222"/>',
            f'<text x="{plot_left + plot_width / 2:.2f}" y="{height - 28}" '
            'text-anchor="middle" font-size="14">Load factor α</text>',
            f'<text x="20" y="{plot_top + plot_height / 2:.2f}" '
            'text-anchor="middle" font-size="14" '
            f'transform="rotate(-90 20 {plot_top + plot_height / 2:.2f})">'
            "Average comparisons</text>",
        )
    )

    for label, values, color, is_measured in series:
        points = " ".join(
            f"{x_position(result.load_factor):.2f},{y_position(value):.2f}"
            for result, value in zip(results, values)
        )
        if is_measured:
            for result, value in zip(results, values):
                svg_lines.append(
                    f'<circle cx="{x_position(result.load_factor):.2f}" '
                    f'cy="{y_position(value):.2f}" r="4" fill="{color}"/>'
                )
        else:
            svg_lines.append(
                f'<polyline points="{points}" fill="none" stroke="{color}" '
                'stroke-width="2"/>'
            )

    legend_x, legend_y = 825, 125
    for index, (label, _, color, is_measured) in enumerate(series):
        y = legend_y + index * 34
        if is_measured:
            svg_lines.append(
                f'<circle cx="{legend_x}" cy="{y - 4}" r="4" fill="{color}"/>'
            )
        else:
            svg_lines.append(
                f'<line x1="{legend_x - 8}" y1="{y - 4}" '
                f'x2="{legend_x + 8}" y2="{y - 4}" stroke="{color}" '
                'stroke-width="2"/>'
            )
        svg_lines.append(f'<text x="{legend_x + 18}" y="{y}">{label}</text>')

    svg_lines.extend(("</g>", "</svg>"))
    path.write_text("\n".join(svg_lines) + "\n", encoding="utf-8")


def _print_table(results: list[ExperimentResult]) -> None:
    print(
        "α\t체이닝 성공\t체이닝 실패\t선형 성공\t선형 실패"
        "\t체이닝 성공 이론\t체이닝 실패 이론\t선형 성공 이론\t선형 실패 이론"
    )
    for result in results:
        print(
            f"{result.load_factor:.1f}\t"
            f"{result.chaining_successful_average:.4f}\t"
            f"{result.chaining_unsuccessful_average:.4f}\t"
            f"{result.linear_successful_average:.4f}\t"
            f"{result.linear_unsuccessful_average:.4f}\t"
            f"{result.chaining_successful_theoretical:.4f}\t"
            f"{result.chaining_unsuccessful_theoretical:.4f}\t"
            f"{result.linear_successful_theoretical:.4f}\t"
            f"{result.linear_unsuccessful_theoretical:.4f}"
        )


def main() -> None:
    results = run_experiment()
    _write_csv(results, _CSV_PATH)
    _write_svg(results, _SVG_PATH)
    _print_table(results)
    print(f"\nSaved {_CSV_PATH}")
    print(f"Saved {_SVG_PATH}")


if __name__ == "__main__":
    main()

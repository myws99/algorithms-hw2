"""Measure average chain nodes examined for successful and failed searches."""

import csv
import random
from dataclasses import dataclass
from pathlib import Path

from src.hash_table import HashTable


BUCKET_COUNT = 4093
LOAD_FACTORS = (0.25, 0.5, 1.0, 2.0, 3.0, 4.0)
RANDOM_SEED = 2026

_OUTPUT_DIRECTORY = Path(__file__).resolve().parent
_CSV_PATH = _OUTPUT_DIRECTORY / "results.csv"
_SVG_PATH = _OUTPUT_DIRECTORY / "probe.svg"


@dataclass(frozen=True)
class ExperimentResult:
    load_factor: float
    bucket_count: int
    item_count: int
    successful_average: float
    unsuccessful_average: float

    @property
    def actual_load_factor(self) -> float:
        return self.item_count / self.bucket_count

    @property
    def successful_theoretical(self) -> float:
        return 1 + self.load_factor / 2

    @property
    def unsuccessful_theoretical(self) -> float:
        return self.load_factor


def count_probes(
    table: HashTable[int], key: str, *, expected_present: bool
) -> int:
    """Count chain nodes visited while searching for key."""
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

    if found != expected_present:
        outcome = "found" if found else "not found"
        expectation = "present" if expected_present else "absent"
        raise RuntimeError(f"Expected key to be {expectation}, but it was {outcome}")

    return probes


def _make_keys(count: int, namespace: str, rng: random.Random) -> list[str]:
    return [
        f"https://example.com/{namespace}/{rng.getrandbits(128):032x}/{index}"
        for index in range(count)
    ]


def run_experiment() -> list[ExperimentResult]:
    """Run each target load factor using deterministic URL keys."""
    rng = random.Random(RANDOM_SEED)
    results = []

    for load_factor in LOAD_FACTORS:
        # Round to the nearest integer because some target N values are fractional.
        item_count = int(load_factor * BUCKET_COUNT + 0.5)
        stored_keys = _make_keys(item_count, "stored", rng)
        missing_keys = _make_keys(item_count, "missing", rng)

        table: HashTable[int] = HashTable(BUCKET_COUNT)
        for index, key in enumerate(stored_keys):
            table.put(key, index)

        successful_probes = sum(
            count_probes(table, key, expected_present=True) for key in stored_keys
        )
        unsuccessful_probes = sum(
            count_probes(table, key, expected_present=False) for key in missing_keys
        )

        results.append(
            ExperimentResult(
                load_factor=load_factor,
                bucket_count=BUCKET_COUNT,
                item_count=item_count,
                successful_average=successful_probes / item_count,
                unsuccessful_average=unsuccessful_probes / item_count,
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
                "successful_measured",
                "successful_theoretical",
                "unsuccessful_measured",
                "unsuccessful_theoretical",
            )
        )
        for result in results:
            writer.writerow(
                (
                    f"{result.load_factor:.2f}",
                    result.bucket_count,
                    result.item_count,
                    f"{result.actual_load_factor:.6f}",
                    f"{result.successful_average:.6f}",
                    f"{result.successful_theoretical:.6f}",
                    f"{result.unsuccessful_average:.6f}",
                    f"{result.unsuccessful_theoretical:.6f}",
                )
            )


def _write_svg(results: list[ExperimentResult], path: Path) -> None:
    width, height = 850, 480
    plot_left, plot_top = 75, 45
    plot_width, plot_height = 480, 350
    plot_bottom = plot_top + plot_height
    x_max, y_max = 4.0, 4.0

    def x_position(value: float) -> float:
        return plot_left + value / x_max * plot_width

    def y_position(value: float) -> float:
        return plot_bottom - value / y_max * plot_height

    svg_lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        "<title>Average hash-table search probes by load factor</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="12" fill="#222">',
    ]

    for tick in range(5):
        x = x_position(float(tick))
        y = y_position(float(tick))
        svg_lines.extend(
            (
                f'<line x1="{x:.2f}" y1="{plot_top}" x2="{x:.2f}" '
                f'y2="{plot_bottom}" stroke="#e5e7eb"/>',
                f'<text x="{x:.2f}" y="{plot_bottom + 20}" text-anchor="middle">'
                f"{tick}</text>",
                f'<line x1="{plot_left}" y1="{y:.2f}" x2="{plot_left + plot_width}" '
                f'y2="{y:.2f}" stroke="#e5e7eb"/>',
                f'<text x="{plot_left - 12}" y="{y + 4:.2f}" text-anchor="end">'
                f"{tick}</text>",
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
            "Average compared nodes</text>",
        )
    )

    successful_color = "#2563eb"
    unsuccessful_color = "#dc2626"
    successful_theory = " ".join(
        f"{x_position(result.load_factor):.2f},"
        f"{y_position(result.successful_theoretical):.2f}"
        for result in results
    )
    unsuccessful_theory = " ".join(
        f"{x_position(result.load_factor):.2f},"
        f"{y_position(result.unsuccessful_theoretical):.2f}"
        for result in results
    )
    svg_lines.extend(
        (
            f'<polyline points="{successful_theory}" fill="none" '
            f'stroke="{successful_color}" stroke-width="2"/>',
            f'<polyline points="{unsuccessful_theory}" fill="none" '
            f'stroke="{unsuccessful_color}" stroke-width="2"/>',
        )
    )

    for result in results:
        svg_lines.extend(
            (
                f'<circle cx="{x_position(result.load_factor):.2f}" '
                f'cy="{y_position(result.successful_average):.2f}" r="4" '
                f'fill="{successful_color}"/>',
                f'<circle cx="{x_position(result.load_factor):.2f}" '
                f'cy="{y_position(result.unsuccessful_average):.2f}" r="4" '
                f'fill="{unsuccessful_color}"/>',
            )
        )

    legend_x, legend_y = 600, 150
    legend_entries = (
        ("Successful measured", "circle", successful_color),
        ("Successful theory: 1 + α/2", "line", successful_color),
        ("Unsuccessful measured", "circle", unsuccessful_color),
        ("Unsuccessful theory: α", "line", unsuccessful_color),
    )
    for index, (label, marker, color) in enumerate(legend_entries):
        y = legend_y + index * 28
        if marker == "circle":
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
        "α\tN\tN/M\t성공 측정\t성공 이론\t실패 측정\t실패 이론"
    )
    for result in results:
        print(
            f"{result.load_factor:g}\t{result.item_count}\t"
            f"{result.actual_load_factor:.4f}\t"
            f"{result.successful_average:.4f}\t"
            f"{result.successful_theoretical:.4f}\t"
            f"{result.unsuccessful_average:.4f}\t"
            f"{result.unsuccessful_theoretical:.4f}"
        )


def main() -> None:
    results = run_experiment()
    _write_csv(results, _CSV_PATH)
    _write_svg(results, _SVG_PATH)
    _print_table(results)
    print(f"\nSaved {_CSV_PATH.relative_to(Path.cwd())}")
    print(f"Saved {_SVG_PATH.relative_to(Path.cwd())}")


if __name__ == "__main__":
    main()

"""CBO's February 2026 OASI and DI baseline tables load and hold together.

The series under ``calibration/gov/cbo/oasdi`` transcribe CBO 51308 (OASI)
and 51307 (DI), 2025-2036. CBO rounds each published figure, so its totals
differ from the sums of its rows by rounding; each check allows half a
published unit per rounded figure in the identity, and no more. Anchor cells
guard against an edit that shifts a row. Nothing in the model reads these
series, which the last test checks, so adding them cannot change any output.

The checks read the YAML and build only this subtree with policyengine-core,
not the full tax-benefit system.
"""

from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters import ParameterNode

PACKAGE = Path(__file__).resolve().parents[1]
ROOT = PACKAGE / "parameters" / "calibration" / "gov" / "cbo" / "oasdi"
YEARS = list(range(2025, 2037))
BILLION = 1_000_000_000
THOUSAND = 1_000
FILES = (
    "oasi/outlays.yaml",
    "oasi/beneficiaries.yaml",
    "oasi/average_monthly_benefit.yaml",
    "di/outlays.yaml",
    "di/beneficiaries.yaml",
    "di/disabled_worker_flows.yaml",
    "di/average_monthly_benefit.yaml",
)
OASI_TYPES = (
    "retired_workers",
    "retired_worker_spouses",
    "retired_worker_children",
    "survivor_children",
    "survivor_mothers_and_fathers",
    "aged_widows_and_widowers",
    "disabled_widows_and_widowers",
)


def load(name):
    return yaml.safe_load((ROOT / name).read_text())


def series(node):
    return {key.year: value for key, value in node["values"].items()}


def leaves(node, path=()):
    if "values" in node:
        yield ".".join(path), node
        return
    for key, child in node.items():
        if key not in ("description", "metadata"):
            yield from leaves(child, path + (key,))


@pytest.mark.parametrize("name", FILES)
def test_every_series_covers_2025_through_2036(name):
    found = list(leaves(load(name)))
    assert found
    for path, node in found:
        assert sorted(series(node)) == YEARS, f"{name}:{path}"
        assert all(isinstance(v, int) and v >= 0 for v in series(node).values())


def test_oasi_outlay_rows_sum_to_the_total():
    data = load("oasi/outlays.yaml")
    rows = OASI_TYPES + ("lump_sum_death_benefit",)
    total = series(data["total"])
    # Nine figures rounded to $0.1 billion, plus parents of deceased workers,
    # which CBO prints as * (under $0.05 billion a year) and are omitted.
    tolerance = 9 * 0.05 * BILLION + 0.05 * BILLION
    for year in YEARS:
        rows_sum = sum(series(data[row])[year] for row in rows)
        assert abs(total[year] - rows_sum) <= tolerance, year


def test_oasi_beneficiary_rows_sum_to_the_total():
    data = load("oasi/beneficiaries.yaml")
    rows = OASI_TYPES + ("survivor_parents",)
    total = series(data["total"])
    tolerance = (len(rows) + 1) * 0.5 * THOUSAND
    for year in YEARS:
        rows_sum = sum(series(data[row])[year] for row in rows)
        assert abs(total[year] - rows_sum) <= tolerance, year


def test_di_outlay_components_sum_to_the_total():
    data = load("di/outlays.yaml")
    rows = (
        "regular_benefits",
        "retroactive_benefits",
        "vocational_rehabilitation_and_other",
    )
    total = series(data["total"])
    tolerance = (len(rows) + 1) * 0.05 * BILLION
    for year in YEARS:
        rows_sum = sum(series(data[row])[year] for row in rows)
        assert abs(total[year] - rows_sum) <= tolerance, year


def test_di_beneficiaries_and_flows_agree():
    beneficiaries = load("di/beneficiaries.yaml")
    workers = beneficiaries["disabled_workers"]
    flows = load("di/disabled_worker_flows.yaml")
    total = series(beneficiaries["total"])
    all_workers = series(workers["all"])
    men, women = series(workers["men"]), series(workers["women"])
    spouses, children = (
        series(beneficiaries["disabled_worker_spouses"]),
        series(beneficiaries["disabled_worker_children"]),
    )
    start, awards = series(flows["start_of_year"]), series(flows["awards"])
    exits, end = series(flows["exits"]), series(flows["end_of_year"])
    for year in YEARS:
        assert abs(
            total[year] - all_workers[year] - spouses[year] - children[year]
        ) <= (4 * 0.5 * THOUSAND), year
        assert abs(all_workers[year] - men[year] - women[year]) <= 3 * 0.5 * THOUSAND
        # Exits are stored as positive counts.
        assert abs(start[year] + awards[year] - exits[year] - end[year]) <= (
            4 * 0.5 * THOUSAND
        ), year
        # CBO prints the same end-of-year count in both blocks.
        assert end[year] == all_workers[year], year
        if year > YEARS[0]:
            assert start[year] == end[year - 1], year


def test_di_all_worker_average_lies_between_men_and_women():
    workers = load("di/average_monthly_benefit.yaml")["disabled_workers"]
    for year in YEARS:
        women, men = series(workers["women"])[year], series(workers["men"])[year]
        assert women <= series(workers["all"])[year] <= men, year


@pytest.fixture(scope="module")
def tree():
    return ParameterNode("oasdi", directory_path=str(ROOT))


@pytest.mark.parametrize(
    "path, instant, expected",
    [
        ("oasi.outlays.total", "2025-01-01", 1_411_200_000_000),
        ("oasi.outlays.aged_widows_and_widowers", "2036-01-01", 201_300_000_000),
        ("oasi.beneficiaries.retired_workers", "2025-01-01", 53_841_000),
        ("oasi.beneficiaries.retired_workers", "2036-01-01", 65_583_000),
        ("oasi.beneficiaries.survivor_parents", "2033-01-01", 0),
        ("oasi.average_monthly_benefit.retired_workers", "2029-01-01", 2_392),
        ("oasi.average_monthly_benefit.survivor_parents", "2036-01-01", 2_553),
        ("di.outlays.retroactive_benefits", "2028-01-01", 18_100_000_000),
        ("di.beneficiaries.disabled_workers.all", "2036-01-01", 7_655_000),
        ("di.disabled_worker_flows.awards", "2025-01-01", 696_000),
        ("di.disabled_worker_flows.exits", "2036-01-01", 789_000),
        ("di.average_monthly_benefit.disabled_worker_children", "2025-01-01", 527),
    ],
)
def test_the_tree_loads_and_anchor_cells_match_cbo(tree, path, instant, expected):
    node = tree
    for part in path.split("."):
        node = getattr(node, part)
    assert node(instant) == expected


@pytest.mark.parametrize("name", FILES)
def test_every_series_resolves_by_attribute(tree, name):
    """A child named like a node attribute (``children``, ``name``) would be
    shadowed: attribute access would return the attribute, not the series."""
    stem = name.removesuffix(".yaml").replace("/", ".")
    for path, _ in leaves(load(name)):
        node = tree
        for part in f"{stem}.{path}".split("."):
            node = getattr(node, part)
        assert node.name == f"oasdi.{stem}.{path}"


COUNTS_AND_AVERAGES = tuple(name for name in FILES if "outlays" not in name)


@pytest.fixture(scope="module")
def propagated_tree():
    """The subtree with file metadata passed to each series, as the system
    does when it loads parameters."""
    from policyengine_core.parameters import propagate_parameter_metadata

    return propagate_parameter_metadata(
        ParameterNode("oasdi", directory_path=str(ROOT))
    )


@pytest.mark.parametrize("name", COUNTS_AND_AVERAGES)
def test_counts_and_averages_are_marked_as_not_national_totals(propagated_tree, name):
    """``per_capita_uprating.is_national_total_path`` classifies by path
    prefix, so it reads every series here as a national total and would divide
    it by population. Each count, average and flow carries
    ``national_total: false`` for a classifier to read instead, and the next
    test keeps every series here off uprating paths until one does."""
    stem = name.removesuffix(".yaml").replace("/", ".")
    for path, _ in leaves(load(name)):
        node = propagated_tree
        for part in f"{stem}.{path}".split("."):
            node = getattr(node, part)
        assert node.metadata.get("national_total") is False, path


def test_nothing_in_the_model_reads_these_series():
    needle = "calibration.gov.cbo.oasdi"
    this_file = Path(__file__).resolve()
    readers = [
        path.relative_to(PACKAGE)
        for suffix in ("*.py", "*.yaml")
        for path in PACKAGE.rglob(suffix)
        if path.resolve() != this_file and needle in path.read_text(errors="ignore")
    ]
    assert readers == []

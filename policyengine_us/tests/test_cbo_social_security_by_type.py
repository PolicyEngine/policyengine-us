"""CBO's February 2026 OASI and DI baseline tables load and hold together.

The series under ``calibration/gov/cbo/oasdi`` transcribe CBO 51308 (OASI)
and 51307 (DI), 2025-2036. CBO rounds each published figure, so its totals
differ from the sums of its rows by rounding; each check allows half a
published unit per rounded figure in the identity, plus, for OASI outlays,
the range CBO's footnote gives for the omitted parents' row. Anchor cells,
one or more per series, guard against an edit that moves a row by a year,
and every average benefit must rise each year, as CBO's do. No Python or
YAML file in the package outside the tests names their path, except the
data-year projection, which reads the retired-worker average; the last test
checks that.

What each step builds:

- This module imports nothing from ``policyengine_us``. Its checks read the
  YAML, and its fixtures build only the ``oasdi`` subtree with
  policyengine-core.
- Ordinary pytest collection builds the full tax-benefit system before any
  fixture runs. ``policyengine_us/conftest.py`` sits inside the package, so
  importing it runs ``policyengine_us/__init__.py``, which imports
  ``policyengine_us.system``, and that module builds
  ``system = CountryTaxBenefitSystem()`` when imported. That cost belongs to
  collection: one pytest process pays it once, shared by every test it runs.
- To run this module without building the system, skip conftest files:

      uv run pytest --noconftest policyengine_us/tests/test_cbo_social_security_by_type.py

  ``policyengine_us/tests`` has no ``__init__.py``, so pytest then imports
  this file as a top-level module, not through the package.

The checks that reject these counts, averages and flows as uprating paths
need the package; they are in ``tests/core/test_per_capita_uprating.py``.
"""

from datetime import date
from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters import ParameterNode

PACKAGE = Path(__file__).resolve().parents[1]
ROOT = PACKAGE / "parameters" / "calibration" / "gov" / "cbo" / "oasdi"
YEARS = list(range(2025, 2037))
JANUARY_FIRSTS = [date(year, 1, 1) for year in YEARS]
# The YAML stores dollars and people. CBO publishes outlays in billions of
# dollars to one decimal and counts in thousands, so a published figure is
# within half a unit of its exact value: $50 million, or 500 people.
HALF_TENTH_OF_A_BILLION = 50_000_000
HALF_THOUSAND = 500
# CBO 51308, page 3: "* = between zero and $500 million".
STAR_CEILING = 500_000_000
# CBO prints the parents' outlays as * in every year, but their sums as 0.1
# for 2027-2031 and 0.2 for 2027-2036, which are rounded from sums under
# $150 million and from $150 million to $250 million. No year is negative, so
# a year in 2027-2031 is under $150 million, and a year in 2032-2036 is under
# $250 million less the $50 million or more that 2027-2031 hold.
PARENTS_CEILING = {
    **{year: 150_000_000 for year in range(2027, 2032)},
    **{year: 200_000_000 for year in range(2032, 2037)},
}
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
    """A series' values by year. Every key must be January 1."""
    values = node["values"]
    assert all(key == date(key.year, 1, 1) for key in values), list(values)
    return {key.year: value for key, value in values.items()}


def leaves(node, path=()):
    if "values" in node:
        yield ".".join(path), node
        return
    for key, child in node.items():
        if key not in ("description", "metadata"):
            yield from leaves(child, path + (key,))


def all_series():
    """Every series, by its path below ``oasdi``."""
    return {
        f"{name.removesuffix('.yaml').replace('/', '.')}.{path}": node
        for name in FILES
        for path, node in leaves(load(name))
    }


@pytest.mark.parametrize("name", FILES)
def test_every_series_covers_2025_through_2036(name):
    found = list(leaves(load(name)))
    assert found
    for path, node in found:
        assert sorted(node["values"]) == JANUARY_FIRSTS, f"{name}:{path}"
        # ``type`` rather than ``isinstance``: YAML reads yes and no as bools.
        assert all(type(v) is int and v >= 0 for v in series(node).values())


# Each table's stored unit and period, and one unit of its last printed
# digit in that unit: outlays are printed in billions of dollars to one
# decimal place, counts and disabled-worker flows in thousands of people, and
# average monthly benefits in whole dollars.
TABLE_UNITS = {
    "oasi/outlays.yaml": ("currency-USD", "year", 100_000_000),
    "oasi/beneficiaries.yaml": ("person", "year", 1_000),
    "oasi/average_monthly_benefit.yaml": ("currency-USD", "month", 1),
    "di/outlays.yaml": ("currency-USD", "year", 100_000_000),
    "di/beneficiaries.yaml": ("person", "year", 1_000),
    "di/disabled_worker_flows.yaml": ("person", "year", 1_000),
    "di/average_monthly_benefit.yaml": ("currency-USD", "month", 1),
}


@pytest.mark.parametrize("name", FILES)
def test_every_value_is_a_whole_number_of_printed_units(name):
    """Each value is a whole number of its table's printed units: an outlay
    or count one dollar or one person off its printed figure would pass the
    rounding identities, and fails here. Averages are printed in whole
    dollars, so this checks only that they are whole; a dollar off is caught
    by transcription review, not here. Each table's unit and period are
    pinned, so a table labelled with another unit cannot borrow that unit's
    step."""
    data = load(name)
    unit, period, step = TABLE_UNITS[name]
    assert (data["metadata"]["unit"], data["metadata"]["period"]) == (unit, period)
    for path, node in leaves(data):
        for year, value in series(node).items():
            assert type(value) is int and value % step == 0, (name, path, year)


def oasi_outlay_residual_is_possible(residual, year):
    """Whether the OASI outlay total less its eight stored rows can take this
    value in ``year``. Nine figures are rounded, each to within $50 million:
    the total, seven types and the lump-sum death benefit. The rest is the
    parents' row, which CBO prints as * and defines as "between zero and $500
    million"; from 2027 its printed sums bound it more tightly."""
    rounding = (len(OASI_TYPES) + 2) * HALF_TENTH_OF_A_BILLION
    ceiling = PARENTS_CEILING.get(year, STAR_CEILING)
    return -rounding <= residual < rounding + ceiling


@pytest.mark.parametrize(
    "year, residual, possible",
    [
        (2025, -450_000_000, True),
        (2025, -450_000_001, False),
        (2026, 900_000_000, True),
        (2026, 950_000_000, False),
        (2027, 500_000_000, True),
        (2031, 600_000_000, False),
        (2032, 600_000_000, True),
        (2036, 650_000_000, False),
    ],
)
def test_oasi_outlay_residual_bound_follows_cbos_figures(year, residual, possible):
    """Rounding moves the residual by up to $450 million either way. In 2025
    and 2026 only the footnote bounds the parents' row, so a residual of $900
    million is possible; in 2031 it must be under $600 million and in 2032
    under $650 million."""
    assert oasi_outlay_residual_is_possible(residual, year) is possible


def test_oasi_outlay_rows_sum_to_the_total():
    """Parents of deceased workers print as * in every year and are omitted,
    so the total minus the eight rows shown is the parents' outlays plus
    rounding: at least -$450 million, and less than $950 million in 2025 and
    2026, $600 million in 2027-2031 and $650 million in 2032-2036. This table
    prints rows of $0.2 billion as numbers, so each * is probably under $50
    million, but the test uses only bounds CBO's figures state."""
    data = load("oasi/outlays.yaml")
    rows = OASI_TYPES + ("lump_sum_death_benefit",)
    total = series(data["total"])
    for year in YEARS:
        residual = total[year] - sum(series(data[row])[year] for row in rows)
        assert oasi_outlay_residual_is_possible(residual, year), year


def test_oasi_beneficiary_rows_sum_to_the_total():
    data = load("oasi/beneficiaries.yaml")
    rows = OASI_TYPES + ("survivor_parents",)
    total = series(data["total"])
    tolerance = (len(rows) + 1) * HALF_THOUSAND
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
    tolerance = (len(rows) + 1) * HALF_TENTH_OF_A_BILLION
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
        ) <= (4 * HALF_THOUSAND), year
        assert abs(all_workers[year] - men[year] - women[year]) <= 3 * HALF_THOUSAND
        # Exits are stored as positive counts.
        assert abs(start[year] + awards[year] - exits[year] - end[year]) <= (
            4 * HALF_THOUSAND
        ), year
        # CBO prints the same end-of-year count in both blocks.
        assert end[year] == all_workers[year], year
        if year > YEARS[0]:
            assert start[year] == end[year - 1], year


@pytest.mark.parametrize(
    "name", ["oasi/average_monthly_benefit.yaml", "di/average_monthly_benefit.yaml"]
)
def test_every_average_benefit_rises_every_year(name):
    """Every average in both tables rises each year. Moving part of a row
    past its anchors fails here if it leaves a value at or below the one
    before; a move that keeps every step rising passes."""
    found = list(leaves(load(name)))
    assert found
    for path, node in found:
        values = series(node)
        for year in YEARS[1:]:
            assert values[year] > values[year - 1], f"{name}:{path}:{year}"


def test_di_all_worker_average_lies_between_men_and_women():
    workers = load("di/average_monthly_benefit.yaml")["disabled_workers"]
    for year in YEARS:
        women, men = series(workers["women"])[year], series(workers["men"])[year]
        assert women <= series(workers["all"])[year] <= men, year


# Cells from CBO's tables, one or more for every series. Each series has a
# cell that differs from the year before and one that differs from the year
# after (the same cell where it can be), so a row moved a year either way
# fails. A step series is anchored on both sides of a change; the lump-sum
# death benefit is the same in every year, so no move can change it. A few
# first- and last-year cells are anchored too.
ANCHORS = {
    "oasi.outlays.total": {2025: 1_411_200_000_000, 2026: 1_496_000_000_000},
    "oasi.outlays.retired_workers": {2027: 1_356_500_000_000},
    "oasi.outlays.retired_worker_spouses": {2028: 46_500_000_000},
    "oasi.outlays.retired_worker_children": {2029: 9_800_000_000},
    "oasi.outlays.survivor_children": {2030: 33_300_000_000},
    "oasi.outlays.survivor_mothers_and_fathers": {
        2026: 1_700_000_000,
        2027: 1_600_000_000,
    },
    "oasi.outlays.aged_widows_and_widowers": {
        2032: 173_900_000_000,
        2036: 201_300_000_000,
    },
    "oasi.outlays.disabled_widows_and_widowers": {2029: 2_300_000_000},
    "oasi.outlays.lump_sum_death_benefit": {2030: 200_000_000},
    "oasi.beneficiaries.total": {2035: 73_199_000},
    "oasi.beneficiaries.retired_workers": {
        2025: 53_841_000,
        2026: 55_267_000,
        2036: 65_583_000,
    },
    "oasi.beneficiaries.retired_worker_spouses": {2027: 2_058_000},
    "oasi.beneficiaries.retired_worker_children": {2028: 733_000},
    "oasi.beneficiaries.survivor_children": {2029: 1_984_000},
    "oasi.beneficiaries.survivor_mothers_and_fathers": {2030: 78_000},
    "oasi.beneficiaries.aged_widows_and_widowers": {2031: 3_447_000},
    "oasi.beneficiaries.disabled_widows_and_widowers": {2032: 158_000},
    # CBO prints ** (fewer than 500 people) from 2033, stored as 0.
    "oasi.beneficiaries.survivor_parents": {2032: 1_000, 2033: 0},
    "oasi.average_monthly_benefit.retired_workers": {2029: 2_392, 2034: 2_842},
    "oasi.average_monthly_benefit.retired_worker_spouses": {2035: 1_323},
    "oasi.average_monthly_benefit.retired_worker_children": {2026: 989},
    "oasi.average_monthly_benefit.survivor_children": {2027: 1_250},
    "oasi.average_monthly_benefit.survivor_mothers_and_fathers": {2028: 1_518},
    "oasi.average_monthly_benefit.aged_widows_and_widowers": {2029: 2_184},
    "oasi.average_monthly_benefit.disabled_widows_and_widowers": {2030: 1_131},
    "oasi.average_monthly_benefit.survivor_parents": {2031: 2_154, 2036: 2_553},
    "di.outlays.total": {2032: 204_700_000_000},
    "di.outlays.regular_benefits": {2033: 191_100_000_000},
    "di.outlays.retroactive_benefits": {
        2028: 18_100_000_000,
        2034: 21_600_000_000,
    },
    "di.outlays.vocational_rehabilitation_and_other": {
        2035: 200_000_000,
        2036: 300_000_000,
    },
    "di.beneficiaries.total": {2026: 8_347_000},
    "di.beneficiaries.disabled_workers.all": {2027: 7_309_000, 2036: 7_655_000},
    "di.beneficiaries.disabled_workers.men": {2028: 3_676_000},
    "di.beneficiaries.disabled_workers.women": {2029: 3_667_000},
    "di.beneficiaries.disabled_worker_spouses": {2030: 78_000},
    "di.beneficiaries.disabled_worker_children": {2031: 1_060_000},
    "di.disabled_worker_flows.start_of_year": {2032: 7_389_000},
    "di.disabled_worker_flows.awards": {2025: 696_000, 2033: 857_000},
    "di.disabled_worker_flows.exits": {2034: 785_000, 2036: 789_000},
    "di.disabled_worker_flows.end_of_year": {2035: 7_585_000},
    "di.average_monthly_benefit.disabled_workers.all": {2026: 1_695},
    "di.average_monthly_benefit.disabled_workers.men": {2027: 1_912},
    "di.average_monthly_benefit.disabled_workers.women": {2028: 1_644},
    "di.average_monthly_benefit.disabled_worker_spouses": {2029: 508},
    "di.average_monthly_benefit.disabled_worker_children": {2025: 527, 2030: 620},
}


def test_every_series_has_an_anchor():
    assert set(ANCHORS) == set(all_series())
    empty = sorted(path for path, cells in ANCHORS.items() if not cells)
    assert empty == [], empty


def moved(values, step):
    """A series moved ``step`` years later (earlier if negative); the year
    left empty at one end repeats its neighbour."""
    return {year: values[min(max(year - step, YEARS[0]), YEARS[-1])] for year in YEARS}


@pytest.mark.parametrize("step", [1, -1])
def test_anchors_catch_a_series_moved_by_a_year(step):
    for path, node in all_series().items():
        values = series(node)
        shifted = moved(values, step)
        if shifted == values:
            continue
        caught = any(shifted[year] != value for year, value in ANCHORS[path].items())
        assert caught, path


@pytest.fixture(scope="module")
def tree():
    return ParameterNode("oasdi", directory_path=str(ROOT))


@pytest.mark.parametrize("path", list(ANCHORS))
def test_the_tree_loads_and_anchor_cells_match_cbo(tree, path):
    node = tree
    for part in path.split("."):
        node = getattr(node, part)
    for year, expected in ANCHORS[path].items():
        assert node(f"{year}-01-01") == expected, year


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
    """Their paths are under ``calibration.gov.cbo.``, a national-total family
    for ``tools/per_capita_uprating.py``. Each count, average and flow carries
    ``national_total: false``, which that module reads: it never divides them
    by population and rejects them as uprating paths."""
    stem = name.removesuffix(".yaml").replace("/", ".")
    for path, _ in leaves(load(name)):
        node = propagated_tree
        for part in f"{stem}.{path}".split("."):
            node = getattr(node, part)
        assert node.metadata.get("national_total") is False, path


def test_readme_cites_ssa_december_2025_outturn():
    text = (ROOT / "README.md").read_text()
    assert "statcomps/supplement/2026/5a.html#table5.a1" in text
    assert "once published" not in text


def test_only_the_data_year_projection_names_the_oasdi_path():
    """Of the .py and .yaml files in the package outside ``tests``, only the
    data-year projection contains ``cbo.oasdi`` or ``cbo/oasdi``, and it
    names one series, the retired-worker average it grows uncovered records
    by. That catches the dotted path, written in full or from ``cbo``, and a
    file path to the folder. A reader that builds the path some other way,
    or lives in another repository, would pass."""
    needles = ("cbo.oasdi", "cbo/oasdi")
    tests = PACKAGE / "tests"
    readers = {
        path.relative_to(PACKAGE): path.read_text(errors="ignore")
        for suffix in ("*.py", "*.yaml")
        for path in PACKAGE.rglob(suffix)
        if not path.is_relative_to(tests)
        and any(needle in path.read_text(errors="ignore") for needle in needles)
    }
    projection = Path("tools/social_security/data_year_projection.py")
    assert list(readers) == [projection]
    named = {
        line.strip().strip('",')
        for line in readers[projection].splitlines()
        if any(needle in line for needle in needles)
    }
    assert named == {
        "calibration.gov.cbo.oasdi.oasi.average_monthly_benefit.retired_workers"
    }

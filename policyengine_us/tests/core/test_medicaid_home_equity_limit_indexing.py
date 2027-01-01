"""Projection of the Medicaid long-term care home equity limits.

42 USC 1396p(f)(1)(C) increases the limits from year to year by CPI-U,
rounded to the nearest $1,000. Each limit's uprating metadata grows its
statutory base by the cumulative change in September CPI-U since 2009. These
tests check CMS's year-to-year method against its published bulletins, then
check the projected parameter values.

Published figures (CMS SSI and spousal impoverishment bulletins, chart page):
2020 cib062420-new p.2, 2021 cib060421 p.2, 2022 cib06022022_0 p.2,
2025 cib05282025 p.2, 2026 cib04272026 p.2.
"""

from decimal import ROUND_HALF_UP, Decimal

import pytest

from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.tests.core._parameter_trees import (
    grown,
    metadata_in_file,
    tree_from_data,
)

# The value at each January is the not seasonally adjusted CPI-U of the
# September before it.
SEPTEMBER_CPI = system.parameters.gov.bls.cpi.cpi_u_nsa_september_spliced
HOME_EQUITY = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity

# "CPI Increase for <year>" in each bulletin's chart.
PUBLISHED_CPI_INCREASE = {2020: 1.7, 2021: 1.4, 2022: 5.4, 2025: 2.4, 2026: 3.0}
# (minimum, maximum) home equity limits in each bulletin's chart.
PUBLISHED_LIMITS = {
    2020: (595_000, 893_000),
    2021: (603_000, 906_000),
    2022: (636_000, 955_000),
    2025: (730_000, 1_097_000),
    2026: (752_000, 1_130_000),
}


def _cms_cpi_u_percentage_increase(year):
    """CMS's "CPI Increase" for ``year``: the September-to-September change in
    CPI-U ending the September before, to one decimal place, never negative."""
    prior = Decimal(repr(SEPTEMBER_CPI(f"{year - 1}-01-01")))
    current = Decimal(repr(SEPTEMBER_CPI(f"{year}-01-01")))
    change = 100 * (current / prior - 1)
    return float(max(change.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), 0))


def _to_nearest_thousand(amount):
    thousands = (amount / 1_000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return float(thousands * 1_000)


@pytest.mark.parametrize("year, percentage", PUBLISHED_CPI_INCREASE.items())
def test_cpi_increase_matches_cms(year, percentage):
    assert _cms_cpi_u_percentage_increase(year) == percentage


@pytest.mark.parametrize("start, end", [(2020, 2021), (2021, 2022), (2022, 2025)])
@pytest.mark.parametrize("bound", [0, 1])
def test_year_to_year_increases_reproduce_cms_limits(start, end, bound):
    # 2021 separates the methods: $893,000 x 1.014 rounds to $906,000, while
    # the unrounded 1.371% increase would give $905,000. 2022 -> 2025 chains
    # through 2023 and 2024, whose bulletins are not cited here.
    limit = PUBLISHED_LIMITS[start][bound]
    for year in range(start + 1, end + 1):
        percentage = Decimal(str(_cms_cpi_u_percentage_increase(year)))
        limit = _to_nearest_thousand(Decimal(str(limit)) * (100 + percentage) / 100)
    assert limit == PUBLISHED_LIMITS[end][bound]


def test_published_limits_are_parameter_values():
    for year, (minimum, _) in PUBLISHED_LIMITS.items():
        assert HOME_EQUITY.minimum_limit(f"{year}-01-01") == minimum
    for year in (2025, 2026):
        assert HOME_EQUITY.limit(f"{year}-01-01") == PUBLISHED_LIMITS[year][1]
        assert (
            HOME_EQUITY.agricultural_limit(f"{year}-01-01")
            == (PUBLISHED_LIMITS[year][1])
        )


@pytest.mark.parametrize(
    "name, statutory_base",
    [("minimum_limit", 500_000), ("agricultural_limit", 750_000)],
)
def test_indexed_limits_are_projected_year_to_year_on_january_1(name, statutory_base):
    parameter = getattr(HOME_EQUITY, name)
    september_2009 = Decimal(repr(SEPTEMBER_CPI("2010-01-01")))
    for year in range(2027, 2041):
        multiplier = max(
            Decimal(repr(SEPTEMBER_CPI(f"{year}-01-01"))) / september_2009,
            Decimal(1),
        )
        current = parameter(f"{year}-01-01")
        assert current == _to_nearest_thousand(statutory_base * multiplier)
        for month in ["02", "07", "12"]:
            assert parameter(f"{year}-{month}-01") == current


def test_2027_projected_limits_match_rulespec_statutory_bases():
    """2027 applies one common cumulative CPI-U factor from September 2009 to
    the statutory $500,000 and $750,000 bases ($780,000 and $1,170,000),
    matching RuleSpec us/statutes/42/1396p/f.yaml."""
    assert HOME_EQUITY.minimum_limit("2027-01-01") == 780_000
    assert HOME_EQUITY.agricultural_limit("2027-01-01") == 1_170_000
    assert HOME_EQUITY.limit("2027-01-01") == 1_170_000
    assert HOME_EQUITY.minimum_limit("2029-01-01") == 810_000


HOME_EQUITY_FILES = "gov/hhs/medicaid/eligibility/long_term_care/home_equity"
HOME_EQUITY_PATH = HOME_EQUITY_FILES.replace("/", ".")


def _home_equity_tree(
    minimum, agricultural, non_agricultural, september_cpi, copy_base_period=None
):
    """The three limits, with the metadata their files state, grown on a
    September CPI-U index of ``september_cpi``. ``copy_base_period``, if
    given, replaces the base period of the growth block in the
    non-agricultural limit's copy of the agricultural limit."""
    limits = {
        name: {
            "values": values,
            "metadata": metadata_in_file(f"{HOME_EQUITY_FILES}/{name}.yaml"),
        }
        for name, values in (
            ("minimum_limit", minimum),
            ("agricultural_limit", agricultural),
            ("limit", non_agricultural),
        )
    }
    # The non-agricultural limit's copy of the agricultural limit's law values
    # changes with them.
    arguments = limits["limit"]["metadata"]["calculated"]["arguments"]
    arguments["agricultural_limit"]["values"] = dict(agricultural)
    if copy_base_period is not None:
        copy_growth = arguments["agricultural_limit"]["uprating"]
        copy_growth["grow_from"]["base"]["period"] = copy_base_period
    return grown(
        tree_from_data(
            {
                "gov": {
                    "hhs": {
                        "medicaid": {
                            "eligibility": {"long_term_care": {"home_equity": limits}}
                        }
                    },
                    "bls": {
                        "cpi": {
                            "cpi_u_nsa_september_spliced": {"values": september_cpi}
                        }
                    },
                }
            }
        )
    ).gov.hhs.medicaid.eligibility.long_term_care.home_equity


def test_a_copy_that_cannot_grow_names_the_amount_it_copies():
    """An error while core grows a calculation's copy of a policy amount names
    the amount and the calculated parameter, not the tree it grows on."""
    with pytest.raises(ValueError) as raised:
        _home_equity_tree(
            minimum={"2026-01-01": 752_000},
            agricultural={"2026-01-01": 1_130_000},
            non_agricultural={"2026-01-01": 1_130_000},
            september_cpi={"2009-01-01": 100.0, "2027-01-01": 110.0},
            # No September CPI-U is stated for 2001.
            copy_base_period=2001,
        )
    message = str(raised.value)
    assert f"{HOME_EQUITY_PATH}.agricultural_limit" in message
    assert f"{HOME_EQUITY_PATH}.limit" in message


def test_cumulative_home_equity_indexing_rounds_once_matching_statute():
    """Two 0.14% CPI-U increases from $500,000 yield $501,000 when compounded
    cumulatively and rounded once per 42 USC 1396p(f)(1)(C), vs $502,000 under
    year-by-year intermediate $1,000 rounding."""
    home_equity = _home_equity_tree(
        minimum={"2026-01-01": 500_000},
        agricultural={"2026-01-01": 750_000},
        non_agricultural={"2026-01-01": 750_000, "2028-01-01": 1_000_000},
        september_cpi={
            "2010-01-01": 100.0,
            "2026-01-01": 100.0,
            "2027-01-01": 100.14,
            "2028-01-01": 100.14 * 1.0014,
        },
    )
    assert home_equity.minimum_limit("2027-01-01") == 501_000
    assert home_equity.minimum_limit("2028-01-01") == 501_000


def test_a_september_below_the_2009_base_keeps_the_base_amount():
    """A fall in the index is not an increase over the base: after the
    minimum limit grows to $550,000, a September CPI-U below September 2009's
    takes it to its $500,000 base, below the year before's, and a later rise
    grows it from that base again."""
    home_equity = _home_equity_tree(
        minimum={"2026-01-01": 500_000},
        agricultural={"2026-01-01": 750_000},
        non_agricultural={"2026-01-01": 750_000, "2028-01-01": 1_000_000},
        september_cpi={
            "2010-01-01": 100.0,
            "2026-01-01": 100.0,
            "2027-01-01": 110.0,
            "2028-01-01": 98.0,
            "2029-01-01": 101.0,
        },
    )
    # 500,000 x 1.10 = 550,000.
    assert home_equity.minimum_limit("2027-01-01") == 550_000
    # 500,000 x 0.98 = 490,000, below the base.
    assert home_equity.minimum_limit("2028-01-01") == 500_000
    # 500,000 x 1.01 = 505,000.
    assert home_equity.minimum_limit("2029-01-01") == 505_000


def test_non_agricultural_limit_is_the_indexed_maximum_until_the_2028_cap():
    assert HOME_EQUITY.limit("2027-01-01") == HOME_EQUITY.agricultural_limit(
        "2027-01-01"
    )
    for year in range(2028, 2041):
        assert HOME_EQUITY.limit(f"{year}-01-01") == 1_000_000
        assert HOME_EQUITY.agricultural_limit(f"{year}-01-01") > 1_000_000


def test_chassis_screen_reads_each_years_agricultural_limit():
    # The projected limits move with the CPI-U forecast, so the boundaries are
    # read from the parameters rather than written into a YAML case.
    limit_2028 = HOME_EQUITY.agricultural_limit("2028-01-01")
    limit_2029 = HOME_EQUITY.agricultural_limit("2029-01-01")
    assert limit_2029 > limit_2028
    equity = {"above_2028_limit": limit_2028 + 1, "at_limit": limit_2029}
    equity["above_limit"] = limit_2029 + 1
    people = {
        name: {
            "receives_medicaid_long_term_care_services": {"2029": True},
            "home_is_on_agricultural_land": {"2029": True},
            "home_equity": {"2029": value},
        }
        for name, value in equity.items()
    }
    situation = {"people": people}
    for group in ["tax_units", "spm_units", "families", "marital_units", "households"]:
        situation[group] = {f"{name}_{group}": {"members": [name]} for name in people}
    simulation = Simulation(situation=situation)
    eligible = simulation.calculate(
        "is_medicaid_long_term_care_home_equity_eligible", 2029
    )
    assert eligible.tolist() == [True, True, False]


@pytest.mark.parametrize("agricultural_published_through", [2026, 2027])
@pytest.mark.parametrize("minimum_published_through", [2026, 2027])
def test_each_limit_follows_its_own_published_coverage(
    agricultural_published_through,
    minimum_published_through,
):
    # Publishing the 2027 agricultural limit before the non-agricultural one
    # must not leave the non-agricultural 2027 limit at its 2026 value.
    minimum = {"2025-01-01": 730_000, "2026-01-01": 752_000}
    if minimum_published_through == 2027:
        # A separately published value takes precedence over the projection.
        minimum["2027-01-01"] = 776_000
    agricultural = {"2025-01-01": 1_097_000, "2026-01-01": 1_130_000}
    if agricultural_published_through == 2027:
        agricultural["2027-01-01"] = 1_164_000
    home_equity = _home_equity_tree(
        minimum=minimum,
        agricultural=agricultural,
        non_agricultural={
            "2025-01-01": 1_097_000,
            "2026-01-01": 1_130_000,
            "2028-01-01": 1_000_000,
        },
        september_cpi={
            "2010-01-01": 100.0,
            "2025-01-01": 146.0,
            "2026-01-01": 150.0,
            "2027-01-01": 155.0,
            "2028-01-01": 160.0,
        },
    )
    assert home_equity.limit("2027-01-01") == home_equity.agricultural_limit(
        "2027-01-01"
    )
    assert home_equity.limit("2027-01-01") > 1_130_000
    assert home_equity.limit("2028-01-01") == 1_000_000
    # $750,000 x 155 / 100 = $1,162,500, which rounds up to $1,163,000.
    expected_agricultural = (
        1_164_000 if agricultural_published_through == 2027 else 1_163_000
    )
    assert home_equity.agricultural_limit("2027-01-01") == expected_agricultural
    expected_minimum = 776_000 if minimum_published_through == 2027 else 775_000
    assert home_equity.minimum_limit("2027-01-01") == expected_minimum
    # Later years grow from the statutory bases, whatever was published.
    assert home_equity.agricultural_limit("2028-01-01") == 1_200_000
    assert home_equity.minimum_limit("2028-01-01") == 800_000

"""Projection of the Medicaid long-term care home equity limits.

42 USC 1396p(f)(1)(C) increases the limits from year to year by CPI-U,
rounded to the nearest $1,000. ``extend_medicaid_home_equity_limits`` projects
them the way CMS computes them. These tests check that method against CMS's
published bulletins, then check the projected parameter values.

Published figures (CMS SSI and spousal impoverishment bulletins, chart page):
2020 cib062420-new p.2, 2021 cib060421 p.2, 2022 cib06022022_0 p.2,
2025 cib05282025 p.2, 2026 cib04272026 p.2.
"""

from types import SimpleNamespace

import pytest

from policyengine_us import Simulation
from policyengine_core.parameters import ParameterNode

from policyengine_us.parameters.uprating_extensions import (
    STATUTORY_HOME_EQUITY_MAXIMUM_BASE,
    STATUTORY_HOME_EQUITY_MINIMUM_BASE,
    adjust_home_equity_limit_by_multiplier,
    adjust_home_equity_limit_for_inflation,
    extend_medicaid_home_equity_limits,
    get_cms_cpi_u_percentage_increase,
    get_statutory_home_equity_cpi_u_multiplier,
    get_statutory_home_equity_cumulative_cpi_u_multiplier,
)
from policyengine_us.system import system

CPI = system.parameters.gov.bls.cpi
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


@pytest.mark.parametrize("year, percentage", PUBLISHED_CPI_INCREASE.items())
def test_cpi_increase_matches_cms(year, percentage):
    assert get_cms_cpi_u_percentage_increase(CPI, year) == percentage


@pytest.mark.parametrize("start, end", [(2020, 2021), (2021, 2022), (2022, 2025)])
@pytest.mark.parametrize("bound", [0, 1])
def test_year_to_year_increases_reproduce_cms_limits(start, end, bound):
    # 2021 separates the methods: $893,000 x 1.014 rounds to $906,000, while
    # the unrounded 1.371% increase would give $905,000. 2022 -> 2025 chains
    # through 2023 and 2024, whose bulletins are not cited here.
    limit = PUBLISHED_LIMITS[start][bound]
    for year in range(start + 1, end + 1):
        limit = adjust_home_equity_limit_for_inflation(
            limit, get_cms_cpi_u_percentage_increase(CPI, year)
        )
    assert limit == PUBLISHED_LIMITS[end][bound]


class _Series:
    """A minimal stand-in for a dated CPI parameter."""

    def __init__(self, values):
        self.values = values
        self.values_list = [SimpleNamespace(instant_str=date) for date in values]

    def __call__(self, date):
        return self.values[date]


@pytest.mark.parametrize("current, percentage", [(99.0, 0), (101.0, 1.0)])
def test_a_falling_index_is_not_an_increase(current, percentage):
    cpi = SimpleNamespace(
        cpi_u_nsa_september=_Series({"2030-09-01": 100.0, "2031-09-01": current}),
        cpi_u=None,
    )
    assert get_cms_cpi_u_percentage_increase(cpi, 2032) == percentage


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
    [
        ("minimum_limit", STATUTORY_HOME_EQUITY_MINIMUM_BASE),
        ("agricultural_limit", STATUTORY_HOME_EQUITY_MAXIMUM_BASE),
    ],
)
def test_indexed_limits_are_projected_year_to_year_on_january_1(name, statutory_base):
    parameter = getattr(HOME_EQUITY, name)
    for year in range(2027, 2041):
        cum_multiplier = get_statutory_home_equity_cumulative_cpi_u_multiplier(
            CPI, year
        )
        current = parameter(f"{year}-01-01")
        assert current == adjust_home_equity_limit_by_multiplier(
            statutory_base,
            cum_multiplier,
        )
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
    sim = Simulation(
        situation={
            "people": {
                "co_at": {
                    "age": {"2027": 75},
                    "is_ssi_aged_blind_disabled": {"2027": True},
                    "medicaid_ltss_setting": {"2027-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2027-01": "NONE"},
                    "medicaid_ltss_home_ownership_share": {"2027-01": 1},
                    "medicaid_ltss_home_market_value": {"2027-01": 1_170_000},
                },
                "co_over": {
                    "age": {"2027": 75},
                    "is_ssi_aged_blind_disabled": {"2027": True},
                    "medicaid_ltss_setting": {"2027-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2027-01": "NONE"},
                    "medicaid_ltss_home_ownership_share": {"2027-01": 1},
                    "medicaid_ltss_home_market_value": {"2027-01": 1_171_500},
                },
            },
            "marital_units": {
                "m1": {"members": ["co_at"]},
                "m2": {"members": ["co_over"]},
            },
            "households": {
                "h1": {"members": ["co_at"], "state_code": {"2027": "CO"}},
                "h2": {"members": ["co_over"], "state_code": {"2027": "CO"}},
            },
        }
    )
    assert sim.calculate("medicaid_ltss_home_equity_eligible", "2027-01").tolist() == [
        True,
        False,
    ]


def test_cumulative_home_equity_indexing_rounds_once_matching_statute():
    """Two 0.14% CPI-U increases from $500,000 yield $501,000 when compounded
    cumulatively and rounded once per 42 USC 1396p(f)(1)(C), vs $502,000 under
    year-by-year intermediate $1,000 rounding."""
    septembers = {
        "2025-09-01": 100.0,
        "2026-09-01": 100.14,
        "2027-09-01": 100.14 * 1.0014,
    }
    parameters = ParameterNode(
        data={
            "gov": {
                "hhs": {
                    "medicaid": {
                        "eligibility": {
                            "long_term_care": {
                                "home_equity": {
                                    "minimum_limit": {
                                        "values": {"2026-01-01": 500_000}
                                    },
                                    "agricultural_limit": {
                                        "values": {"2026-01-01": 500_000}
                                    },
                                    "limit": {
                                        "values": {
                                            "2026-01-01": 500_000,
                                            "2028-01-01": 1_000_000,
                                        }
                                    },
                                }
                            }
                        }
                    }
                },
                "bls": {
                    "cpi": {
                        "cpi_u_nsa_september": {"values": septembers},
                        "cpi_u": {"values": septembers},
                    }
                },
            }
        }
    )
    extend_medicaid_home_equity_limits(parameters, end_year=2028)
    he = parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
    assert he.minimum_limit("2027-01-01") == 501_000
    assert he.minimum_limit("2028-01-01") == 501_000
    assert he.agricultural_limit("2028-01-01") == 501_000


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
    non_agricultural = {
        "2025-01-01": 1_097_000,
        "2026-01-01": 1_130_000,
        "2028-01-01": 1_000_000,
    }
    septembers = {
        f"{year}-09-01": 100 * 1.03 ** (year - 2024) for year in range(2024, 2031)
    }
    parameters = ParameterNode(
        data={
            "gov": {
                "hhs": {
                    "medicaid": {
                        "eligibility": {
                            "long_term_care": {
                                "home_equity": {
                                    "minimum_limit": {"values": minimum},
                                    "agricultural_limit": {"values": agricultural},
                                    "limit": {"values": non_agricultural},
                                }
                            }
                        }
                    }
                },
                "bls": {
                    "cpi": {
                        "cpi_u_nsa_september": {"values": septembers},
                        "cpi_u": {"values": septembers},
                    }
                },
            }
        }
    )
    extend_medicaid_home_equity_limits(parameters, end_year=2030)
    home_equity = parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
    assert home_equity.limit("2027-01-01") == home_equity.agricultural_limit(
        "2027-01-01"
    )
    assert home_equity.limit("2027-01-01") > 1_130_000
    assert home_equity.limit("2028-01-01") == 1_000_000
    from decimal import Decimal

    expected_ag_2028 = (
        adjust_home_equity_limit_by_multiplier(1_164_000, Decimal("1.03"))
        if agricultural_published_through == 2027
        else adjust_home_equity_limit_by_multiplier(
            1_130_000, Decimal("1.03") * Decimal("1.03")
        )
    )
    assert home_equity.agricultural_limit("2028-01-01") == expected_ag_2028
    expected_minimum = 776_000 if minimum_published_through == 2027 else 775_000
    assert home_equity.minimum_limit("2027-01-01") == expected_minimum
    expected_min_2028 = (
        adjust_home_equity_limit_by_multiplier(776_000, Decimal("1.03"))
        if minimum_published_through == 2027
        else adjust_home_equity_limit_by_multiplier(
            752_000, Decimal("1.03") * Decimal("1.03")
        )
    )
    assert home_equity.minimum_limit("2028-01-01") == expected_min_2028

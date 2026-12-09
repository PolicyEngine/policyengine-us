"""Direct statutory 42 USC 1396r-5(g) CPI-U indexing and projection of federal spousal standards.

These parameter-tree checks cannot use the YAML policy runner: they exercise
projection coverage, direct statutory CPI-U ratio indexing, and forecast
normalization without building additional simulations. Statute 42 USC 1396r-5(g)
increases the September 1988 statutory bases ($12,000 / $60,000 / $1,500) by
the exact September-to-September BLS CPI-U (CUUR0000SA0) ratio from September
1988 (119.8) to September of the preceding year without extra-statutory 0.1%
intermediate percentage rounding; final dollar amounts are rounded to cents.
"""

from decimal import Decimal, ROUND_HALF_UP

import pytest

from policyengine_core.parameters import ParameterNode
from policyengine_us.parameters.uprating_extensions import (
    extend_medicaid_spousal_impoverishment_standards,
    get_cms_spousal_impoverishment_multiplier,
)
from policyengine_us.system import system

FEDERAL = (
    system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
)
STATUTORY_STANDARDS = {
    # year: (prior_sept_cpi_u, CSRA minimum, CSRA maximum, MMMNA maximum)
    2020: ("256.759", 25_718.76, 128_593.82, 3_214.85),
    2021: ("260.280", 26_071.45, 130_357.26, 3_258.93),
    2022: ("274.310", 27_476.79, 137_383.97, 3_434.60),
    2025: ("315.301", 31_582.74, 157_913.69, 3_947.84),
    2026: ("324.800", 32_534.22, 162_671.12, 4_066.78),
    2027: ("336.940", 33_750.25, 168_751.25, 4_218.78),
}


@pytest.mark.parametrize("year, expected", STATUTORY_STANDARDS.items())
def test_cumulative_indexing_reproduces_statute(year, expected):
    cpi_str, minimum, maximum, mmmna = expected
    multiplier = get_cms_spousal_impoverishment_multiplier(system.parameters, year)
    expected_ratio = float(Decimal(cpi_str) / Decimal("119.8"))
    assert multiplier == pytest.approx(expected_ratio, rel=0.0, abs=1e-12)
    date = f"{year}-01-01"
    assert FEDERAL.csra.minimum(date) == pytest.approx(minimum, rel=0.0, abs=1e-9)
    assert FEDERAL.csra.maximum(date) == pytest.approx(maximum, rel=0.0, abs=1e-9)
    assert FEDERAL.mmmna.maximum(date) == pytest.approx(mmmna, rel=0.0, abs=1e-9)
    assert round(FEDERAL.csra.minimum_base(date) * multiplier, 2) == pytest.approx(
        minimum, rel=0.0, abs=1e-9
    )
    assert round(FEDERAL.csra.maximum_base(date) * multiplier, 2) == pytest.approx(
        maximum, rel=0.0, abs=1e-9
    )
    assert round(FEDERAL.mmmna.maximum_base(date) * multiplier, 2) == pytest.approx(
        mmmna, rel=0.0, abs=1e-9
    )


def test_published_and_projected_standards_are_january_parameters():
    assert FEDERAL.csra.minimum("2026-01-01") == pytest.approx(
        32_534.22, rel=0.0, abs=1e-9
    )
    assert FEDERAL.csra.maximum("2026-01-01") == pytest.approx(
        162_671.12, rel=0.0, abs=1e-9
    )
    assert FEDERAL.mmmna.maximum("2026-01-01") == pytest.approx(
        4_066.78, rel=0.0, abs=1e-9
    )
    assert FEDERAL.csra.minimum("2027-01-01") == pytest.approx(
        33_750.25, rel=0.0, abs=1e-9
    )
    assert FEDERAL.csra.maximum("2027-01-01") == pytest.approx(
        168_751.25, rel=0.0, abs=1e-9
    )
    assert FEDERAL.mmmna.maximum("2027-01-01") == pytest.approx(
        4_218.78, rel=0.0, abs=1e-9
    )
    for month in ("02", "07", "12"):
        assert FEDERAL.csra.minimum(f"2027-{month}-01") == pytest.approx(
            33_750.25, rel=0.0, abs=1e-9
        )
        assert FEDERAL.csra.maximum(f"2027-{month}-01") == pytest.approx(
            168_751.25, rel=0.0, abs=1e-9
        )
        assert FEDERAL.mmmna.maximum(f"2027-{month}-01") == pytest.approx(
            4_218.78, rel=0.0, abs=1e-9
        )
    for year in range(2028, 2041):
        multiplier = get_cms_spousal_impoverishment_multiplier(system.parameters, year)
        for parameter, statutory_base in (
            (FEDERAL.csra.minimum, FEDERAL.csra.minimum_base),
            (FEDERAL.csra.maximum, FEDERAL.csra.maximum_base),
            (FEDERAL.mmmna.maximum, FEDERAL.mmmna.maximum_base),
        ):
            current = parameter(f"{year}-01-01")
            expected = float(
                (
                    Decimal(str(statutory_base(f"{year}-01-01")))
                    * Decimal(str(multiplier))
                ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            )
            assert current == pytest.approx(expected, rel=0.0, abs=1e-9)
            for month in ("02", "07", "12"):
                assert parameter(f"{year}-{month}-01") == current
    assert FEDERAL.csra.minimum("2027-01-01") > FEDERAL.csra.minimum("2026-01-01")


def _parameters(published_maximum=False, minimum_base=12_000, rounding_interval=0.1):
    maximum = {"2026-01-01": 162_660}
    if published_maximum:
        maximum["2027-01-01"] = 200_000
    return ParameterNode(
        data={
            "gov": {
                "hhs": {
                    "medicaid": {
                        "eligibility": {
                            "long_term_care": {
                                "financial": {
                                    "federal": {
                                        "indexing": {
                                            "base_year": {
                                                "values": {"1989-01-01": 1988}
                                            },
                                            "reference_month": {
                                                "values": {"1989-01-01": 9}
                                            },
                                            "percentage_rounding_interval": {
                                                "values": {
                                                    "1989-01-01": rounding_interval
                                                }
                                            },
                                        },
                                        "csra": {
                                            "minimum": {
                                                "values": {"2026-01-01": 32_532}
                                            },
                                            "maximum": {"values": maximum},
                                            "minimum_base": {
                                                "values": {"1989-01-01": minimum_base}
                                            },
                                            "maximum_base": {
                                                "values": {"1989-01-01": 60_000}
                                            },
                                        },
                                        "mmmna": {
                                            "maximum": {
                                                "values": {"2026-01-01": 4_066.5}
                                            },
                                            "maximum_base": {
                                                "values": {"1989-01-01": 1_500}
                                            },
                                        },
                                    }
                                }
                            }
                        }
                    }
                },
                "bls": {
                    "cpi": {
                        "cpi_u_nsa_september": {
                            "values": {"1988-09-01": 119.8, "2025-09-01": 324.8}
                        },
                        # A different SA level at the common September must
                        # not become an inflation adjustment. The forecast
                        # rises 4% a year regardless of this level difference.
                        "cpi_u": {
                            "values": {
                                "2025-09-01": 300,
                                "2026-09-01": 312,
                                "2027-09-01": 324.48,
                            }
                        },
                    }
                },
            }
        }
    )


def test_projection_normalizes_to_the_last_published_nsa_level():
    parameters = _parameters(rounding_interval=0.1)
    # 324.8 x (312 / 300) / 119.8 = 2.81963272...; with 0.1% rounding,
    # 182.0% gives multiplier 2.820.
    assert get_cms_spousal_impoverishment_multiplier(parameters, 2027) == 2.820
    assert get_cms_spousal_impoverishment_multiplier(parameters, 2026) == 2.711
    extend_medicaid_spousal_impoverishment_standards(parameters, end_year=2030)
    federal = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
    assert federal.csra.minimum("2027-01-01") == 33_840
    assert federal.csra.maximum("2027-01-01") == 169_200
    assert federal.mmmna.maximum("2027-01-01") == 4_230
    assert federal.csra.minimum("2027-01-01") != 32_532 * 1.04

    # With statutory rounding_interval=0, no intermediate 0.1% rounding occurs.
    direct_params = _parameters(rounding_interval=0)
    assert get_cms_spousal_impoverishment_multiplier(
        direct_params, 2027
    ) == pytest.approx(324.8 * (312 / 300) / 119.8)
    extend_medicaid_spousal_impoverishment_standards(direct_params, end_year=2027)
    direct_fed = (
        direct_params.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
    )
    assert direct_fed.csra.maximum("2027-01-01") == pytest.approx(169_177.96)


@pytest.mark.parametrize("published_maximum", [False, True])
def test_each_standard_respects_its_own_published_coverage(published_maximum):
    parameters = _parameters(published_maximum)
    extend_medicaid_spousal_impoverishment_standards(parameters, end_year=2030)
    federal = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
    expected_maximum = 200_000 if published_maximum else 169_200
    assert federal.csra.maximum("2027-01-01") == expected_maximum
    assert federal.csra.minimum("2027-01-01") == 33_840
    assert federal.mmmna.maximum("2027-01-01") == 4_230
    assert federal.csra.maximum("2028-01-01") == 175_920


def test_historical_published_standards_are_preserved():
    parameters = _parameters()
    federal = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
    published = (
        (federal.csra.minimum, 25_728),
        (federal.csra.maximum, 128_640),
        (federal.mmmna.maximum, 3_216),
    )
    for parameter, value in published:
        parameter.update(period="year:2020-01-01:1", value=value)
    extend_medicaid_spousal_impoverishment_standards(parameters, end_year=2030)
    for parameter, value in published:
        assert parameter("2020-01-01") == value


def test_projection_reads_reformed_statutory_bases():
    parameters = _parameters(minimum_base=13_000)
    extend_medicaid_spousal_impoverishment_standards(parameters, end_year=2027)
    federal = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
    assert federal.csra.minimum("2027-01-01") == 36_660
    assert federal.csra.maximum("2027-01-01") == 169_200

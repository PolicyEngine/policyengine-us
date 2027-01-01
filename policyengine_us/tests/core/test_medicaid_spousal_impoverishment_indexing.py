"""Check published federal spousal standards and CPI-U fallback projections."""

from decimal import Decimal, ROUND_HALF_UP

import pytest

from policyengine_core.parameters.operations.get_parameter import get_parameter

from policyengine_us.parameter_calculations.medicare_and_medicaid import (
    CPI_U,
    CPI_U_NSA_SEPTEMBER,
    SPOUSAL_BASE_YEAR,
    SPOUSAL_REFERENCE_MONTH,
    SPOUSAL_ROUNDING_INTERVAL,
    spousal_impoverishment_multiplier,
)
from policyengine_us.system import system
from policyengine_us.tests.core._parameter_trees import (
    grown,
    metadata_in_file,
    tree_from_data,
)

FEDERAL_FILES = "gov/hhs/medicaid/eligibility/long_term_care/financial/federal"


def get_cms_spousal_impoverishment_multiplier(parameters, year):
    """The cumulative CPI-U multiplier for ``year``, read from the tree
    ``parameters``."""
    paths = (
        CPI_U_NSA_SEPTEMBER,
        CPI_U,
        SPOUSAL_BASE_YEAR,
        SPOUSAL_REFERENCE_MONTH,
        SPOUSAL_ROUNDING_INTERVAL,
    )
    return spousal_impoverishment_multiplier(
        {path: get_parameter(parameters, path) for path in paths}, year
    )


FEDERAL = (
    system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
)
CPI_U_STANDARDS = {
    # year: (prior_sept_cpi_u, CSRA minimum, CSRA maximum, MMMNA maximum)
    2020: ("256.759", 25_718.76, 128_593.82, 3_214.85),
    2021: ("260.280", 26_071.45, 130_357.26, 3_258.93),
    2022: ("274.310", 27_476.79, 137_383.97, 3_434.60),
    2025: ("315.301", 31_582.74, 157_913.69, 3_947.84),
    2026: ("324.800", 32_534.22, 162_671.12, 4_066.78),
    2027: ("336.940", 33_750.25, 168_751.25, 4_218.78),
}


@pytest.mark.parametrize("year, expected", CPI_U_STANDARDS.items())
def test_cumulative_indexing_from_statutory_bases(year, expected):
    cpi_str, minimum, maximum, mmmna = expected
    multiplier = get_cms_spousal_impoverishment_multiplier(system.parameters, year)
    expected_ratio = float(Decimal(cpi_str) / Decimal("119.8"))
    assert multiplier == pytest.approx(expected_ratio, rel=0.0, abs=1e-12)
    date = f"{year}-01-01"
    assert round(FEDERAL.csra.minimum_base(date) * multiplier, 2) == pytest.approx(
        minimum, rel=0.0, abs=1e-9
    )
    assert round(FEDERAL.csra.maximum_base(date) * multiplier, 2) == pytest.approx(
        maximum, rel=0.0, abs=1e-9
    )
    assert round(FEDERAL.mmmna.maximum_base(date) * multiplier, 2) == pytest.approx(
        mmmna, rel=0.0, abs=1e-9
    )


# (Minimum CSRA, maximum CSRA, maximum MMMNA)
PUBLISHED_STANDARDS = {
    2020: (25_728, 128_640, 3_216),
    2021: (26_076, 130_380, 3_259.50),
    2022: (27_480, 137_400, 3_435),
    2025: (31_584, 157_920, 3_948),
    2026: (32_532, 162_660, 4_066.50),
    2027: (33_744, 168_720, 4_218),
}


@pytest.mark.parametrize("year, expected", PUBLISHED_STANDARDS.items())
def test_published_standards_apply_throughout_the_year(year, expected):
    for month in ("01", "02", "07", "12"):
        date = f"{year}-{month}-01"
        assert (
            FEDERAL.csra.minimum(date),
            FEDERAL.csra.maximum(date),
            FEDERAL.mmmna.maximum(date),
        ) == expected


def test_unpublished_standards_use_january_cpi_u_projections():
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


def _standard(name, values, copied_values):
    """A standard's values, with the metadata its file states, except that
    its copies of the statutory base and indexing settings in ``arguments``
    hold ``copied_values``, by argument, as the tree's own parameters do."""
    metadata = metadata_in_file(f"{FEDERAL_FILES}/{name}.yaml")
    for argument, value in copied_values.items():
        metadata["calculated"]["arguments"][argument]["values"] = {"1989-01-01": value}
    return {"values": values, "metadata": metadata}


def _parameters(
    published_maximum=False,
    minimum_base=12_000,
    rounding_interval=0.1,
    published_2020=False,
):
    """A small tree of the federal standards and their inputs, not grown."""
    minimum = {"2026-01-01": 32_532}
    maximum = {"2026-01-01": 162_660}
    mmmna_maximum = {"2026-01-01": 4_066.5}
    if published_maximum:
        maximum["2027-01-01"] = 200_000
    if published_2020:
        minimum["2020-01-01"] = 25_728
        maximum["2020-01-01"] = 128_640
        mmmna_maximum["2020-01-01"] = 3_216
    rounding = {"percentage_rounding_interval": rounding_interval}
    return tree_from_data(
        {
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
                                            "minimum": _standard(
                                                "csra/minimum",
                                                minimum,
                                                {**rounding, "base": minimum_base},
                                            ),
                                            "maximum": _standard(
                                                "csra/maximum", maximum, rounding
                                            ),
                                            "minimum_base": {
                                                "values": {"1989-01-01": minimum_base}
                                            },
                                            "maximum_base": {
                                                "values": {"1989-01-01": 60_000}
                                            },
                                        },
                                        "mmmna": {
                                            "maximum": _standard(
                                                "mmmna/maximum",
                                                mmmna_maximum,
                                                rounding,
                                            ),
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
                                "2028-02-01": 330.0,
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
    federal = grown(parameters).gov.hhs.medicaid.eligibility
    federal = federal.long_term_care.financial.federal
    assert federal.csra.minimum("2027-01-01") == 33_840
    assert federal.csra.maximum("2027-01-01") == 169_200
    assert federal.mmmna.maximum("2027-01-01") == 4_230
    assert federal.csra.minimum("2027-01-01") != 32_532 * 1.04

    # With statutory rounding_interval=0, no intermediate 0.1% rounding occurs.
    direct_params = _parameters(rounding_interval=0)
    assert get_cms_spousal_impoverishment_multiplier(
        direct_params, 2027
    ) == pytest.approx(324.8 * (312 / 300) / 119.8)
    direct_fed = grown(direct_params).gov.hhs.medicaid.eligibility
    direct_fed = direct_fed.long_term_care.financial.federal
    assert direct_fed.csra.maximum("2027-01-01") == pytest.approx(169_177.96)


@pytest.mark.parametrize("published_maximum", [False, True])
def test_each_standard_respects_its_own_published_coverage(published_maximum):
    federal = grown(_parameters(published_maximum)).gov.hhs.medicaid.eligibility
    federal = federal.long_term_care.financial.federal
    expected_maximum = 200_000 if published_maximum else 169_200
    assert federal.csra.maximum("2027-01-01") == expected_maximum
    assert federal.csra.minimum("2027-01-01") == 33_840
    assert federal.mmmna.maximum("2027-01-01") == 4_230
    assert federal.csra.maximum("2028-01-01") == 175_920


def test_historical_published_standards_are_preserved():
    federal = grown(_parameters(published_2020=True)).gov.hhs.medicaid.eligibility
    federal = federal.long_term_care.financial.federal
    published = (
        (federal.csra.minimum, 25_728),
        (federal.csra.maximum, 128_640),
        (federal.mmmna.maximum, 3_216),
    )
    for parameter, value in published:
        assert parameter("2020-01-01") == value


def test_projection_reads_the_statutory_base_its_copy_holds():
    federal = grown(_parameters(minimum_base=13_000)).gov.hhs.medicaid.eligibility
    federal = federal.long_term_care.financial.federal
    assert federal.csra.minimum("2027-01-01") == 36_660
    assert federal.csra.maximum("2027-01-01") == 169_200

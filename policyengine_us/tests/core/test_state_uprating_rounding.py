"""Regression coverage for state parameter uprating and rounding."""

from fractions import Fraction
from math import floor, isinf

import pytest
from policyengine_core.parameters import ParameterNode

from policyengine_us import CountryTaxBenefitSystem
from policyengine_us.parameters.uprating_extensions import (
    extend_az_standard_deduction,
    get_az_standard_deduction_cpi,
)


SYSTEM = CountryTaxBenefitSystem()


def _thresholds(scale, period, bracket_indexes=(1, 2, 3)):
    return tuple(scale.brackets[index].threshold(period) for index in bracket_indexes)


def test_ar_income_tax_thresholds_round_down_after_last_published_year():
    scale = SYSTEM.parameters.gov.states.ar.tax.income.rates.main.rate

    assert _thresholds(scale, "2027-01-01", (1, 2, 3, 4)) == (
        5_700,
        11_500,
        16_400,
        27_100,
    )
    assert isinf(scale.brackets[5].threshold("2027-01-01"))
    assert isinf(scale.brackets[6].threshold("2027-01-01"))


def test_nm_low_income_rebate_amounts_round_to_whole_dollars():
    amount = SYSTEM.parameters.gov.states.nm.tax.income.rebates.low_income.amount
    exemption_names = (
        "one_exemption",
        "two_exemptions",
        "three_exemptions",
        "four_exemptions",
        "five_exemptions",
        "six_exemptions",
    )
    projected_amounts = []

    for exemption_name in exemption_names:
        scale = getattr(amount, exemption_name)
        for bracket in scale.brackets:
            uprating = bracket.amount.metadata.get("uprating")
            if isinstance(uprating, dict) and "rounding" in uprating:
                projected_amounts.append(bracket.amount("2026-01-01"))

    assert len(projected_amounts) == 121
    assert all(value == round(value) for value in projected_amounts)
    assert amount.one_exemption.brackets[0].amount("2026-01-01") == 229
    assert amount.five_exemptions.brackets[0].amount("2026-01-01") == 534


def test_or_dependent_standard_deduction_uses_published_then_rounded_values():
    minimum = getattr(
        SYSTEM.parameters.gov.states, "or"
    ).tax.income.deductions.standard.claimable_as_dependent.min

    assert minimum("2025-01-01") == 1_350
    assert minimum("2026-01-01") == 1_350
    assert minimum("2027-01-01") == 1_400


def test_sc_dependent_deductions_round_down_to_ten_dollars():
    parameters = SYSTEM.parameters
    baseline = parameters.gov.states.sc.tax.income.deductions.dependent_exemption.amount
    contributed = parameters.gov.contrib.states.sc.dependent_exemption.amount
    young_child = parameters.gov.states.sc.tax.income.deductions.young_child.amount

    assert baseline("2026-01-01") == 5_040
    assert contributed("2026-01-01") == 5_040
    assert young_child("2026-01-01") == 5_040


def test_sc_income_tax_rounding_applies_to_threshold_not_rates():
    scale = SYSTEM.parameters.gov.states.sc.tax.income.rates

    assert scale.brackets[1].threshold("2027-01-01") == 30_890
    assert scale.brackets[1].rate("2027-01-01") == pytest.approx(0.0521)
    assert scale.brackets[2].rate("2027-01-01") == pytest.approx(0.06)


def test_vt_standard_deductions_round_down_to_fifty_dollars():
    standard = SYSTEM.parameters.gov.states.vt.tax.income.deductions.standard
    base = standard.base("2026-01-01")

    assert standard.additional("2026-01-01") == 1_250
    expected = {
        "JOINT": 15_600,
        "HEAD_OF_HOUSEHOLD": 11_700,
        "SURVIVING_SPOUSE": 15_600,
        "SINGLE": 7_800,
        "SEPARATE": 7_800,
    }
    assert {status: base[status] for status in expected} == expected


@pytest.mark.parametrize(
    ("filing_status", "expected"),
    (
        ("head_of_household", (67_700, 174_850, 283_100)),
        ("joint", (84_350, 203_950, 310_850)),
        ("separate", (42_150, 101_950, 155_400)),
        ("single", (50_500, 122_400, 255_350)),
        ("surviving_spouse", (84_350, 203_950, 310_850)),
    ),
)
def test_vt_income_tax_thresholds_round_down_to_fifty_dollars(
    filing_status,
    expected,
):
    scale = getattr(
        SYSTEM.parameters.gov.states.vt.tax.income.rates,
        filing_status,
    )

    assert _thresholds(scale, "2026-01-01") == expected


@pytest.mark.parametrize(
    ("filing_status", "expected"),
    (
        ("head_of_household", 19_990),
        ("joint", 28_850),
        ("separate", 13_690),
        ("single", 19_990),
    ),
)
def test_wi_standard_deduction_phase_out_thresholds_round_to_ten_dollars(
    filing_status,
    expected,
):
    scale = getattr(
        SYSTEM.parameters.gov.states.wi.tax.income.deductions.standard.phase_out,
        filing_status,
    )

    assert scale.brackets[1].threshold("2026-01-01") == expected


@pytest.mark.parametrize(
    ("filing_status", "published_2026", "projected_2027"),
    (
        ("head_of_household", (15_110, 51_950, 332_720), (15_560, 53_500, 342_640)),
        ("joint", (20_150, 69_260, 443_630), (20_750, 71_320, 456_850)),
        ("separate", (10_080, 34_630, 221_820), (10_380, 35_660, 228_430)),
        ("single", (15_110, 51_950, 332_720), (15_560, 53_500, 342_640)),
    ),
)
def test_wi_income_tax_thresholds_use_published_then_rounded_values(
    filing_status,
    published_2026,
    projected_2027,
):
    scale = getattr(
        SYSTEM.parameters.gov.states.wi.tax.income.rates,
        filing_status,
    )

    assert _thresholds(scale, "2026-01-01") == published_2026
    assert _thresholds(scale, "2027-01-01") == projected_2027


def test_wa_working_families_tax_credit_amounts_round_to_five_dollars():
    scale = SYSTEM.parameters.gov.states.wa.tax.income.credits.working_families_tax_credit.amount

    assert tuple(bracket.amount("2026-01-01") for bracket in scale.brackets) == (
        345,
        675,
        1_020,
        1_360,
    )


def test_wa_millionaires_standard_deduction_uses_biennial_schedule():
    deduction = (
        SYSTEM.parameters.gov.states.wa.tax.income.millionaires_tax.deductions.standard
    )

    assert tuple(deduction(f"{year}-01-01") for year in range(2028, 2036)) == (
        1_000_000,
        1_000_000,
        1_023_000,
        1_023_000,
        1_046_000,
        1_046_000,
        1_070_000,
        1_070_000,
    )


def test_me_standard_deductions_published_2026():
    standard = SYSTEM.parameters.gov.states.me.tax.income.deductions.standard
    base = standard.amount("2026-01-01")
    aged_or_blind = standard.aged_or_blind("2026-01-01")

    expected_base = {
        "SINGLE": 15_700,
        "JOINT": 31_400,
        "SEPARATE": 15_700,
        "HEAD_OF_HOUSEHOLD": 23_550,
        "SURVIVING_SPOUSE": 31_400,
    }
    assert {status: base[status] for status in expected_base} == expected_base

    expected_additional = {
        "SINGLE": 2_050,
        "JOINT": 1_650,
        "SEPARATE": 1_650,
        "HEAD_OF_HOUSEHOLD": 2_050,
        "SURVIVING_SPOUSE": 1_650,
    }
    assert {
        status: aged_or_blind[status] for status in expected_additional
    } == expected_additional


def test_mn_alternate_deduction_reductions_round_down_to_fifty_dollars():
    deductions = SYSTEM.parameters.gov.states.mn.tax.income.deductions
    itemized = deductions.itemized.reduction.alternate.income_threshold("2026-01-01")
    standard = deductions.standard.reduction.alternate.income_threshold("2026-01-01")

    assert itemized == 1_107_750
    assert standard == 1_107_750


def test_mn_marriage_credit_thresholds_use_published_2025():
    marriage = SYSTEM.parameters.gov.states.mn.tax.income.credits.marriage

    assert marriage.minimum_individual_income("2025-01-01") == 31_000
    assert marriage.minimum_taxable_income("2025-01-01") == 48_000


def test_mt_old_age_subtraction_uses_published_2025():
    amount = SYSTEM.parameters.gov.states.mt.tax.income.subtractions.old_age.amount

    assert amount.brackets[0].amount("2025-01-01") == 0
    assert amount.brackets[1].amount("2024-01-01") == 5_500
    assert amount.brackets[1].amount("2025-01-01") == 5_660


AZ_STANDARD_DEDUCTION_STATUSES = ("SINGLE", "SEPARATE", "HEAD_OF_HOUSEHOLD")


@pytest.mark.parametrize("status", AZ_STANDARD_DEDUCTION_STATUSES)
def test_az_standard_deduction_projects_from_2025(status):
    # 26 U.S.C. 63(c)(7)(B)(ii) rounds the increase from the statutory
    # amount down to a multiple of $50. The published 2026 and 2027
    # values come from Rev. Proc. 2025-32 and Rev. Proc. 2026-35.
    arizona = getattr(
        SYSTEM.parameters.gov.states.az.tax.income.deductions.standard.amount, status
    )
    assert arizona("2026-01-01") == (
        24_150 if status == "HEAD_OF_HOUSEHOLD" else 16_100
    )
    assert arizona("2027-01-01") == (
        24_925 if status == "HEAD_OF_HOUSEHOLD" else 16_600
    )
    # CBO tax-year workbook, row 153, 2027–2036. Use the published row
    # independently of the model parameters and their calendar-year series.
    projections = {
        year: Fraction(value)
        for year, value in enumerate(
            (
                "181.654",
                "185.881",
                "189.775",
                "193.600",
                "197.440",
                "201.335",
                "205.302",
                "209.346",
                "213.471",
                "217.680",
            ),
            start=2027,
        )
    }
    # The release-vintage sums for the latest observed window and the
    # statutory base are 2189.091 and 2077.121, respectively.
    window_ratio = Fraction(2_189_091, 2_077_121)
    tail_growth = projections[2036] / projections[2035]
    base = 23_625 if status == "HEAD_OF_HOUSEHOLD" else 15_750
    assert arizona("2025-01-01") == base

    previous = arizona("2027-01-01")
    for year in range(2028, 2101):
        amount = arizona(f"{year}-01-01")
        assert amount >= previous, (status, year)
        previous = amount
        level = projections[min(year, 2036)] * tail_growth ** max(year - 2036, 0)
        inflation = window_ratio * level / projections[2027] - 1
        assert amount == base + 50 * floor(base * inflation / 50), (status, year)
    assert arizona("2035-01-01") > arizona("2027-01-01")


def az_standard_deduction_parameters(monthly_values, projection_values=None):
    bases = {
        "SINGLE": 15_750,
        "SEPARATE": 15_750,
        "HEAD_OF_HOUSEHOLD": 23_625,
        "JOINT": 31_500,
    }
    amounts = {
        status: {"values": {"2025-01-01": base}} for status, base in bases.items()
    }
    cpi = {"c_cpi_u": {"values": monthly_values}}
    if projection_values is not None:
        cpi["tax_year_projection"] = {"c_cpi_u": {"values": projection_values}}
    gov = {
        "bls": {"cpi": cpi},
        "states": {
            "az": {"tax": {"income": {"deductions": {"standard": {"amount": amounts}}}}}
        },
    }
    return ParameterNode("parameters", data={"gov": gov})


def test_az_standard_deduction_includes_august_in_the_inflation_window():
    parameters = az_standard_deduction_parameters(
        {
            "2023-09-01": 100,
            "2026-08-01": 88,
            "2026-09-01": 100,
            "2027-08-01": 112,
            "2027-09-01": 88,
        }
    )
    cpi = parameters.gov.bls.cpi.c_cpi_u
    # Eleven months carry forward 100. August is 112, so the average is 101.
    assert get_az_standard_deduction_cpi(cpi, 2025) == 100
    assert get_az_standard_deduction_cpi(cpi, 2028) == 101

    extend_az_standard_deduction(parameters, end_year=2028)

    # A 1% increase gives $157.50 and $236.25, rounded down to $150 and $200.
    # The joint increase doubles the rounded single increase to $300.
    amount = parameters.gov.states.az.tax.income.deductions.standard.amount
    assert amount.SINGLE("2028-01-01") == 15_900
    assert amount.SEPARATE("2028-01-01") == 15_900
    assert amount.HEAD_OF_HOUSEHOLD("2028-01-01") == 23_825
    assert amount.JOINT("2028-01-01") == 31_800


def test_az_standard_deduction_splices_growth_from_the_tax_year_projection():
    parameters = az_standard_deduction_parameters(
        {
            "2023-09-01": 100,
            "2025-02-01": {"value": 200, "metadata": {"projection": True}},
            "2026-02-01": 112,
            "2027-02-01": {"value": 250, "metadata": {"projection": True}},
        },
        {"2027-01-01": 110, "2028-01-01": 121},
    )

    extend_az_standard_deduction(parameters, end_year=2028)

    amount = parameters.gov.states.az.tax.income.deductions.standard.amount
    # February 2025 has a calendar-year projection and no observation.
    # The 2026 window carries forward 100 for all twelve months.
    assert amount.SINGLE("2026-01-01") == 15_750
    # The last observed window has five months at 100 and seven at 112.
    # Apply 121 / 110 to that 107 average for a 2028 index of 117.7.
    # From 100, the single increase is $2,787.75, which floors to $2,750.
    assert amount.SINGLE("2028-01-01") == 18_500


@pytest.mark.parametrize(
    ("raw_increase", "deduction"),
    (("149.99", 15_850), ("150.00", 15_900), ("150.01", 15_900)),
)
def test_az_standard_deduction_rounds_the_projected_increase_down(
    raw_increase, deduction
):
    # Index growth is (15,750 + raw increase) / 15,750, so applying it to
    # the $15,750 statutory base reproduces the chosen increase exactly.
    parameters = az_standard_deduction_parameters(
        {"2023-09-01": 100, "2026-06-01": 100},
        {
            "2027-01-01": 15_750,
            "2028-01-01": float(15_750 + Fraction(raw_increase)),
        },
    )

    extend_az_standard_deduction(parameters, end_year=2028)

    amount = parameters.gov.states.az.tax.income.deductions.standard.amount
    assert amount.SINGLE("2028-01-01") == deduction


def test_az_joint_standard_deduction_is_twice_the_single_amount():
    # 26 U.S.C. 63(c)(2)(A): the federal basic standard deduction for a joint
    # return is 200% of the single amount, so the Arizona joint amount,
    # indexed in the same manner, is twice the Arizona single amount.
    amount = SYSTEM.parameters.gov.states.az.tax.income.deductions.standard.amount
    for year in range(2025, 2101):
        period = f"{year}-01-01"
        assert amount.JOINT(period) == 2 * amount.SINGLE(period), year

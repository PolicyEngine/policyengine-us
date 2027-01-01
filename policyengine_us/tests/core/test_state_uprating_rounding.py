"""Regression coverage for state parameter uprating and rounding."""

from decimal import ROUND_FLOOR, ROUND_HALF_DOWN, ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import floor, isinf
from pathlib import Path

import pytest

from policyengine_core.parameters import ParameterNode, load_parameter_file
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameters,
)
from policyengine_us.system import system as SYSTEM
from policyengine_us.tests.core._parameter_trees import (
    data_at,
    file_data,
    grown,
    metadata_in_file,
    tree_from_data,
)


PARAMETER_DIR = Path(__file__).parents[2] / "parameters"


def _thresholds(scale, period, bracket_indexes=(1, 2, 3)):
    return tuple(scale.brackets[index].threshold(period) for index in bracket_indexes)


def _observed_september_august_average(cpi, ending_year):
    """Average twelve actual monthly records without using an indexing helper."""
    months = [
        *(f"{ending_year - 1}-{month:02d}-01" for month in range(9, 13)),
        *(f"{ending_year}-{month:02d}-01" for month in range(1, 9)),
    ]
    observations = {
        value.instant_str: Decimal(str(value.value)) for value in cpi.values_list
    }
    # A missing month raises KeyError rather than silently completing the window.
    return sum(observations[month] for month in months) / Decimal(12)


def _wi_independent_indexed_amount(base, index, base_index, prior):
    """Apply the statutory ratio, $10 half-up rounding, and prior-year floor."""
    unrounded = Decimal(str(base)) * Decimal(str(index)) / Decimal(str(base_index))
    rounded = int(unrounded.quantize(Decimal("1E1"), rounding=ROUND_HALF_UP))
    return max(prior, rounded)


def _nearest_100_half_down(amount):
    # Independent of round_arkansas_bound: decimal half-down rounding
    # after rounding the float product to the cent.
    cents = Decimal(str(round(amount, 2)))
    return int((cents / 100).quantize(Decimal(1), rounding=ROUND_HALF_DOWN) * 100)


def test_ar_income_tax_bounds_round_to_nearest_100_from_2026():
    # A.C.A. 26-51-201(d)(1): bracket amounts are indexed "rounding to the
    # nearest one hundred dollars ($100)"; DFA rounded exact $50 ties down.
    # PolicyEngine selects 2026 for the first adjustment. Each annual step
    # adjusts the preceding rounded bound, starting from Act 1's tables.
    main = SYSTEM.parameters.gov.states.ar.tax.income.rates.main
    uprating = SYSTEM.parameters.gov.states.ar.tax.income.uprating
    high_income = main.high_income
    act_1_of_2026 = {
        "rate": (main.rate, (1, 2, 3, 4), (5_600, 11_200, 16_000, 26_400)),
        "high-income threshold": (None, None, (94_700,)),
        "(B) 2% row top": (high_income.rate, (1,), (4_700,)),
        "(C) rows": (
            high_income.bracket_adjustment,
            tuple(range(30)),
            tuple(range(94_700, 97_601, 100)),
        ),
    }
    previous = {name: bases for name, (_, _, bases) in act_1_of_2026.items()}
    differs_from_rounding_down = False
    for year in range(2026, 2036):
        period = f"{year}-01-01"
        factor = uprating(period) / uprating(f"{year - 1}-01-01")
        for name, (scale, indexes, bases) in act_1_of_2026.items():
            if scale is None:
                loaded = (high_income.threshold(period),)
            else:
                loaded = _thresholds(scale, period, indexes)
            expected = tuple(
                _nearest_100_half_down(bound * factor) for bound in previous[name]
            )
            assert loaded == expected, (year, name)
            rounded_down = tuple(
                bound * factor // 100 * 100 for bound in previous[name]
            )
            differs_from_rounding_down |= loaded != rounded_down
            previous[name] = expected
        assert isinf(main.rate.brackets[5].threshold(period))
        assert isinf(main.rate.brackets[6].threshold(period))
    # In 2026, 3% takes $5,600 to $5,768, rounded to $5,800.
    assert differs_from_rounding_down


NM_INCOME = "gov.states.nm.tax.income"
NM_REBATE = f"{NM_INCOME}.rebates.low_income.amount"
NM_CHILD_CREDIT = f"{NM_INCOME}.credits.ctc.amount"
NM_FILES = "gov/states/nm/tax/income"
SEPTEMBER_CPI = "gov.bls.cpi.cpi_u_nsa_september_spliced"


def test_nm_low_income_rebate_amounts_round_to_whole_dollars():
    amount = SYSTEM.parameters.gov.states.nm.tax.income.rebates.low_income.amount
    credit = SYSTEM.parameters.gov.states.nm.tax.income.credits.ctc.amount
    exemption_names = (
        "one_exemption",
        "two_exemptions",
        "three_exemptions",
        "four_exemptions",
        "five_exemptions",
        "six_exemptions",
    )
    projected_amounts = []
    zero_amounts = []

    # New Mexico published its 2026 table in FYI-109, so 2027 is the first
    # year the model projects.
    for exemption_name in exemption_names:
        scale = getattr(amount, exemption_name)
        for bracket in scale.brackets:
            if bracket.amount("2026-01-01") > 0:
                projected_amounts.append(bracket.amount)
            else:
                zero_amounts.append(bracket.amount)

    assert len(projected_amounts) == 121
    credit_amounts = [bracket.amount for bracket in credit.brackets]
    for parameter in projected_amounts + credit_amounts:
        previous = parameter("2026-01-01")
        for year in range(2027, 2101):
            value = parameter(f"{year}-01-01")
            assert value == floor(value) and value >= previous
            previous = value
    # A bracket whose table amount is $0 doesn't grow: it keeps its law
    # values, the last dated 2021, and stays at $0.
    assert len(zero_amounts) == 6
    for parameter in zero_amounts:
        assert max(entry.instant_str for entry in parameter.values_list) == (
            "2021-01-01"
        )
        for year in range(2027, 2101):
            assert parameter(f"{year}-01-01") == 0
    # FYI-109, 2026 table, modified gross income of $0 to $1,000: $230 for
    # one exemption and $538 for five.
    assert amount.one_exemption.brackets[0].amount("2026-01-01") == 230
    assert amount.five_exemptions.brackets[0].amount("2026-01-01") == 538
    # NMSA 7-2-14(F): floor($195 x 336.940 / 274.310) = $239.
    assert amount.one_exemption.brackets[0].amount("2027-01-01") == 239
    # Five exemptions: floor($455 x 336.940 / 274.310) = $558.
    assert amount.five_exemptions.brackets[0].amount("2027-01-01") == 558
    assert credit.brackets[0].amount("2026-01-01") == 656


def _nm_first_amounts_grown_with(september_index):
    """The first amounts of New Mexico's one-exemption rebate table and child
    credit table, grown by their files' metadata from ``september_index``:
    the September CPI-U of the year before, by year."""
    tree = tree_from_data(
        data_at(
            {
                SEPTEMBER_CPI: {
                    "values": {
                        f"{year}-01-01": level
                        for year, level in september_index.items()
                    }
                },
                f"{NM_REBATE}.one_exemption": file_data(
                    f"{NM_FILES}/rebates/low_income/amount/one_exemption.yaml"
                ),
                NM_CHILD_CREDIT: file_data(f"{NM_FILES}/credits/ctc/amount.yaml"),
            }
        )
    )
    root = grown(tree)
    return (
        root.get_child(f"{NM_REBATE}.one_exemption").brackets[0].amount,
        root.get_child(NM_CHILD_CREDIT).brackets[0].amount,
    )


def test_nm_amounts_keep_their_peak_when_the_index_falls():
    """NMSA 7-2-14(F) and 7-2-18.34(D) never lower an amount. September CPI-U
    doubles its September 2021 level by September 2026, then falls back: the
    first rebate stays at 2 x $195, and the child credit at
    floor($600 x 548.620 / 296.808) = $1,109."""
    rebate, child = _nm_first_amounts_grown_with(
        {2022: 274.310, 2023: 296.808, 2026: 324.800, 2027: 548.620, 2028: 274.310}
    )
    assert rebate("2028-01-01") == rebate("2027-01-01") == 390
    assert child("2028-01-01") == child("2027-01-01") == 1_109


def test_nm_child_credit_grows_through_2031_only():
    """NMSA 7-2-18.34(D) adjusts the child credit for tax years up to 2031.
    September CPI-U rises 10% of its 2023 level each year from 2027: the
    credit follows it to floor($600 x 150 / 100) = $900 in 2031, and later
    years keep that."""
    index = {2022: 100, 2023: 100, 2026: 100}
    index.update({year: 100 + 10 * (year - 2026) for year in range(2027, 2036)})
    _, child = _nm_first_amounts_grown_with(index)
    assert child("2027-01-01") == 660
    assert child("2031-01-01") == 900
    for year in range(2032, 2036):
        assert child(f"{year}-01-01") == 900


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
    uprating = SYSTEM.parameters.gov.irs.uprating
    factor = Decimal(str(uprating("2027-01-01"))) / Decimal(str(uprating("2026-01-01")))
    expected_threshold = int(
        (Decimal(30_000) * factor).quantize(Decimal("1E1"), rounding=ROUND_FLOOR)
    )

    assert scale.brackets[1].threshold("2026-01-01") == 30_000
    assert scale.brackets[1].threshold("2027-01-01") == expected_threshold
    assert scale.brackets[1].rate("2027-01-01") == pytest.approx(0.0521)
    assert scale.brackets[2].rate("2027-01-01") == pytest.approx(0.06)


def test_vt_deductions_and_exemption_preserve_published_2025():
    # 2025 Vermont Income Tax Return Booklet, p. 11, and IN-111 line 5e.
    standard = SYSTEM.parameters.gov.states.vt.tax.income.deductions.standard
    base = standard.base("2025-01-01")

    assert standard.additional("2025-01-01") == 1_250
    expected = {
        "JOINT": 15_300,
        "HEAD_OF_HOUSEHOLD": 11_450,
        "SURVIVING_SPOUSE": 15_300,
        "SINGLE": 7_650,
        "SEPARATE": 7_650,
    }
    assert {status: base[status] for status in expected} == expected
    assert (
        SYSTEM.parameters.gov.states.vt.tax.income.exemption.personal("2025-01-01")
        == 5_300
    )


def test_vt_2026_deductions_and_exemption_use_observed_unchained_cpi():
    # These 2026 amounts are calculated estimates pending Vermont publication.
    # 32 V.S.A. 5811(21)(C)-(D): $6,000/$9,000/$12,000 standard deductions,
    # $1,000 additional deduction, and $4,150 exemption. The 2017 base window
    # reproduces published amounts; each increase rounds down to $50.
    nsa = load_parameter_file(str(PARAMETER_DIR / "gov/bls/cpi/cpi_u_nsa.yaml"))
    numerator = _observed_september_august_average(nsa, 2025)
    denominator = _observed_september_august_average(nsa, 2017)
    assert float(numerator) == pytest.approx(319.205)
    assert float(denominator) == pytest.approx(243.391833333333)
    cola = numerator / denominator - 1

    def expected_amount(statutory_base):
        increase = (Decimal(statutory_base) * cola / 50).to_integral_value(
            rounding=ROUND_FLOOR
        ) * 50
        return statutory_base + int(increase)

    tax = SYSTEM.parameters.gov.states.vt.tax.income
    base = tax.deductions.standard.base("2026-01-01")
    for status, statutory_base in (
        ("SINGLE", 6_000),
        ("SEPARATE", 6_000),
        ("HEAD_OF_HOUSEHOLD", 9_000),
        ("JOINT", 12_000),
        ("SURVIVING_SPOUSE", 12_000),
    ):
        assert base[status] == expected_amount(statutory_base), status
    assert tax.deductions.standard.additional("2026-01-01") == expected_amount(1_000)
    assert tax.exemption.personal("2026-01-01") == expected_amount(4_150)


@pytest.mark.parametrize(
    ("filing_status", "expected"),
    (
        ("head_of_household", (68_000, 175_500, 284_150)),
        ("joint", (84_700, 204_750, 312_050)),
        ("separate", (42_350, 102_375, 156_025)),
        ("single", (50_750, 122_850, 256_300)),
        ("surviving_spouse", (84_700, 204_750, 312_050)),
    ),
)
def test_vt_income_tax_thresholds_preserve_published_preliminary_2026(
    filing_status,
    expected,
):
    # IN-114-Instr-2026, p. 2, explicitly labels these rates preliminary.
    # MFS thresholds use $25 increments, as §1(f)(7)(B) prescribes.
    scale = getattr(
        SYSTEM.parameters.gov.states.vt.tax.income.rates,
        filing_status,
    )

    assert _thresholds(scale, "2026-01-01") == expected


@pytest.mark.parametrize(
    ("filing_status", "published_2026", "statutory_base", "base_index"),
    (
        # 2026 Form 1-ES instructions, 2026 Standard Deduction schedules.
        ("head_of_household", 20_120, 10_380, "167.1"),
        ("joint", 29_040, 21_360, "238.316"),
        ("separate", 13_780, 10_140, "238.316"),
        ("single", 20_120, 10_380, "167.1"),
    ),
)
def test_wi_standard_deduction_phase_out_thresholds_use_published_then_statutory_values(
    filing_status,
    published_2026,
    statutory_base,
    base_index,
):
    # 2026 Form 1-ES instructions, p. 2, Standard Deduction Schedules.
    # Future amounts: Wis. Stat. 71.05(22)(dp)-(dt), using prior-August
    # CUUR0000SA0 and the statutory 1999 (single/HOH) or 2015 (joint/MFS) base.
    scale = getattr(
        SYSTEM.parameters.gov.states.wi.tax.income.deductions.standard.phase_out,
        filing_status,
    )
    assert scale.brackets[1].threshold("2026-01-01") == published_2026
    nsa = SYSTEM.parameters.gov.bls.cpi.cpi_u_nsa
    assert nsa("2026-08-01") == 334.980
    base_year = 1999 if filing_status in ("single", "head_of_household") else 2015
    assert nsa(f"{base_year}-08-01") == float(base_index)
    expected_2027 = _wi_independent_indexed_amount(
        statutory_base, "334.980", base_index, published_2026
    )
    assert scale.brackets[1].threshold("2027-01-01") == expected_2027


def test_wi_standard_deduction_maxima_and_crossover_preserve_published_2026():
    # 2026 Form 1-ES instructions, p. 2, including the HOH switch to single.
    standard = SYSTEM.parameters.gov.states.wi.tax.income.deductions.standard
    maxima = standard.max("2026-01-01")
    expected = {
        "SINGLE": 13_960,
        "HEAD_OF_HOUSEHOLD": 18_030,
        "JOINT": 25_840,
        "SURVIVING_SPOUSE": 18_030,  # Wis. Stat. 71.01(5m)
        "SEPARATE": 12_280,
    }
    assert {status: maxima[status] for status in expected} == expected
    assert (
        standard.phase_out.head_of_household.brackets[2].threshold("2026-01-01")
        == 58_827
    )


@pytest.mark.parametrize(
    ("filing_status", "published_2026", "statutory_2025"),
    (
        ("head_of_household", (15_110, 51_950, 332_720), (14_680, 50_480, 323_290)),
        ("joint", (20_150, 69_260, 443_630), (19_580, 67_300, 431_060)),
        ("separate", (10_080, 34_630, 221_820), (9_790, 33_650, 215_530)),
        ("single", (15_110, 51_950, 332_720), (14_680, 50_480, 323_290)),
    ),
)
def test_wi_income_tax_thresholds_use_published_then_rounded_values(
    filing_status,
    published_2026,
    statutory_2025,
):
    # Published 2026: Form 1-ES instructions, p. 3. 2027: Wis. Stat.
    # 71.06(1r), (2)(k)-(L), (2e)(bm) and (c), using Act 15's 2025 bases
    # and actual prior-August CUUR0000SA0. Later August forecasts are proxies.
    scale = getattr(
        SYSTEM.parameters.gov.states.wi.tax.income.rates,
        filing_status,
    )

    assert _thresholds(scale, "2026-01-01") == published_2026
    nsa = SYSTEM.parameters.gov.bls.cpi.cpi_u_nsa
    assert nsa("2024-08-01") == 314.796
    assert nsa("2026-08-01") == 334.980
    expected_2027 = tuple(
        _wi_independent_indexed_amount(base, "334.980", "314.796", prior)
        for base, prior in zip(statutory_2025, published_2026)
    )
    assert _thresholds(scale, "2027-01-01") == expected_2027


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


def _wa_deduction_grown_from(law_values):
    """Washington's millionaires tax standard deduction grown from
    ``law_values``, under a CPI-W that rises 10% in the 12 months to
    September 2029 and 10% in the 12 months to September 2031."""
    deduction = "gov.states.wa.tax.income.millionaires_tax.deductions.standard"
    tree = tree_from_data(
        data_at(
            {
                "gov.bls.cpi.cpi_w": {
                    "values": {
                        "2028-09-01": 100,
                        "2029-09-01": 110,
                        "2030-09-01": 110,
                        "2031-09-01": 121,
                        "2032-09-01": 121,
                        # The 2033 projection makes the series run to 2033.
                        "2033-02-01": 121,
                    }
                },
                deduction: {
                    "values": law_values,
                    "metadata": metadata_in_file(
                        "gov/states/wa/tax/income/millionaires_tax/deductions/standard.yaml"
                    ),
                },
            }
        )
    )
    return grown(tree).get_child(deduction)


def test_wa_millionaires_standard_deduction_grows_from_a_later_law_value():
    """A deduction published for 2030 is the one the October 2031
    adjustment increases, for 2032."""
    grown_deduction = _wa_deduction_grown_from(
        {"2028-01-01": 1_000_000, "2030-01-01": 1_200_000}
    )
    assert grown_deduction("2030-01-01") == 1_200_000
    assert grown_deduction("2031-01-01") == 1_200_000
    # 121 / 110 = 1.1: 1,200,000 x 1.1 = 1,320,000.
    assert grown_deduction("2032-01-01") == 1_320_000


def test_wa_millionaires_standard_deduction_grows_from_a_law_value_dated_mid_year():
    """A deduction in force from 1 July 2031 is the one the October 2031
    adjustment increases, for 2032."""
    grown_deduction = _wa_deduction_grown_from(
        {"2028-01-01": 1_000_000, "2031-07-01": 1_200_000}
    )
    # 121 / 110 = 1.1: 1,200,000 x 1.1 = 1,320,000.
    assert grown_deduction("2032-01-01") == 1_320_000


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
def test_az_standard_deduction_is_indexed_like_the_federal_basic_amount(status):
    # A.R.S. 43-1041(H): the subsection A amounts are adjusted "in the same
    # manner in which the federal basic standard deduction is adjusted for
    # inflation pursuant to section 63". Laws 2026, ch. 140 set those amounts
    # to the federal 2025 amounts, so under current law the Arizona amounts
    # equal the federal ones in every later year. A parent-level uprating key
    # used to leave Arizona at its 2025 amounts from 2026 on. 2027 is the
    # federal amount in Rev. Proc. 2026-35 sec. 3.15(1). After 2027 this checks
    # the model's projection: 26 U.S.C. 63(c)(7)(B)(ii) adds to the 2025 amount
    # its cost-of-living increase since calendar year 2024 (the index's 2025
    # value), rounded down to a multiple of $50.
    arizona = getattr(
        SYSTEM.parameters.gov.states.az.tax.income.deductions.standard.amount, status
    )
    federal = getattr(SYSTEM.parameters.gov.irs.deductions.standard.amount, status)
    uprating = SYSTEM.parameters.gov.irs.uprating
    base = arizona("2025-01-01")
    previous = base
    for year in range(2025, 2101):
        period = f"{year}-01-01"
        amount = arizona(period)
        assert amount == federal(period), (status, year)
        assert amount >= previous, (status, year)
        previous = amount
        if year > 2027:
            increase = Fraction(base) * (
                Fraction(repr(uprating(period)))
                / Fraction(repr(uprating("2025-01-01")))
                - 1
            )
            assert amount == base + floor(increase / 50) * 50, (status, year)
    assert arizona("2035-01-01") > arizona("2027-01-01")


def test_az_joint_standard_deduction_is_twice_the_single_amount():
    # 26 U.S.C. 63(c)(2)(A): the federal basic standard deduction for a joint
    # return is 200% of the single amount, so the Arizona joint amount,
    # indexed in the same manner, is twice the Arizona single amount.
    amount = SYSTEM.parameters.gov.states.az.tax.income.deductions.standard.amount
    assert amount.JOINT.metadata["uprating"] == {
        "parameter": "gov.states.az.tax.income.deductions.standard.amount.SINGLE",
        "rounding": {"type": "nearest", "interval": 100},
    }
    for year in range(2025, 2101):
        period = f"{year}-01-01"
        assert amount.JOINT(period) == 2 * amount.SINGLE(period), year


def _uprating_blocks(node):
    """Every ``uprating`` mapping in a loaded parameter file, at any depth."""
    if isinstance(node, dict):
        uprating = node.get("uprating")
        if isinstance(uprating, dict):
            yield uprating
        for child in node.values():
            yield from _uprating_blocks(child)
    elif isinstance(node, list):
        for child in node:
            yield from _uprating_blocks(child)


@pytest.mark.parametrize("state", ["vt", "wi"])
def test_state_indexes_do_not_follow_federal_chained_cpi(state):
    """Vermont and Wisconsin index their amounts by the unchained CPI-U (32
    V.S.A. 5822(b), Wis. Stat. 71.06(2e)), never by the chained CPI-U that
    federal amounts follow. Each state's index is a calculated parameter, and
    core gives a calculation only the inputs it declares."""
    state_index = f"gov.states.{state}.tax.income.cpi"
    calculated = SYSTEM.parameters.get_child(state_index).metadata["calculated"]
    inputs = calculated["inputs"] if isinstance(calculated, dict) else calculated.inputs
    assert "gov.bls.cpi.c_cpi_u" not in inputs
    assert set(inputs) <= {
        "gov.bls.cpi.cpi_u_nsa",
        "gov.bls.cpi.tax_year_projection.cpi_u",
    }
    indexes = {
        block["index"]["parameter"]
        for file in (PARAMETER_DIR / f"gov/states/{state}/tax/income").rglob("*.yaml")
        for block in _uprating_blocks(file_data(str(file.relative_to(PARAMETER_DIR))))
        if "index" in block
    }
    assert indexes == {state_index}


def _wisconsin_growth(base_period, base_value, never_lower=True):
    """Wisconsin's rule, as its files state it: the base amount times the
    index over its base-year value, to the nearest $10 with halves up, and
    (with ``never_lower``) never lower than the year before (Wis. Stat.
    71.05(22)(dt), 71.06(2e))."""
    growth = {
        "index": {"parameter": "index", "read": {"years_before": 0}},
        "grow_from": {"base": {"period": base_period, "value": base_value}},
        "rounding": {"type": "nearest", "interval": 10},
    }
    if never_lower:
        growth["limits"] = {"minimum": "previous_value"}
    return growth


def _grown_amount(uprating, index_values, law_values):
    """An amount that grows by ``uprating`` on a tree of its own."""
    root = ParameterNode(
        data={
            "index": {"values": index_values},
            "amount": {"values": law_values, "metadata": {"uprating": uprating}},
        }
    )
    uprate_parameters(root)
    return root.amount


@pytest.mark.parametrize(
    ("amount", "expected"),
    (
        ("4.999", 0),
        ("5", 10),
        ("15", 20),
        ("25", 30),
        ("1004.999", 1_000),
        ("1005", 1_010),
    ),
)
def test_wi_half_ten_rounds_up(amount, expected):
    """An index that doesn't change leaves the base amount, rounded. The
    base amount is the law value in the base year, so the year-before
    minimum is left out: it would keep the unrounded base amount."""
    grown = _grown_amount(
        _wisconsin_growth(2001, float(amount), never_lower=False),
        {"2001-01-01": 1.0, "2002-01-01": 1.0},
        {"2001-01-01": float(amount)},
    )
    assert grown("2002-01-01") == expected


def test_wisconsin_growth_is_the_files_rule():
    """The rule the two tests below grow by is the one the Wisconsin
    standard deduction maximum's file states, apart from the index's name."""
    data = file_data("gov/states/wi/tax/income/deductions/standard/max.yaml")
    stated = data["SINGLE"]["metadata"]["uprating"]
    assert stated["index"]["parameter"] == "gov.states.wi.tax.income.cpi"
    rule = _wisconsin_growth(
        stated["grow_from"]["base"]["period"], stated["grow_from"]["base"]["value"]
    )
    assert {**stated, "index": rule["index"]} == rule


def test_wi_indexed_amounts_never_decrease():
    """When the index falls, the published amount stays."""
    grown = _grown_amount(
        _wisconsin_growth(2016, 10_000),
        {
            "2016-01-01": 100.0,
            "2026-01-01": 130.0,
            "2027-01-01": 120.0,
            "2028-01-01": 110.0,
        },
        {"2016-01-01": 10_000, "2026-01-01": 13_000},
    )
    # 10,000 x 120 / 100 = 12,000 and 10,000 x 110 / 100 = 11,000.
    assert grown("2027-01-01") == 13_000
    assert grown("2028-01-01") == 13_000

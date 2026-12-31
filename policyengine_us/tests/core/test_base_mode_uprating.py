"""Base-mode uprating of amounts that statutes index from a base year.

Core's base mode (``metadata.uprating.base``) projects each year after a
parameter's last stated value as

    base + round(base * (index(Y) / index(base.period) - 1))

with ``base.floor`` holding the index ratio at one or above, for statutes
that add "the percentage (if any) by which" the index exceeds its base-year
level. These tests check, on the shipped parameter tree:

(a) the invariants of every base-mode parameter in every projected year
    through 2100: a whole number of rounding steps above the base, never
    below the base, and never falling while its index rises, from the last
    stated value on;
(b) each projection against the formula recomputed here from the index;
(c) each parameter's uprating metadata against a table read from the
    statute, and each projection against that table's constants, so a
    wrong base, base period or rounding rule in the metadata fails;
(d) 26 U.S.C. 63(c)(2): the joint and surviving spouse standard deductions
    equal twice the single amount, and the separate amount the single
    amount, in every year;
(e) a back-test of the amounts the IRS and FNS printed against each
    statute's formula on the model's price series, with each departure
    pinned.

The tests for each program's own index (test_uprating_extensions.py,
test_hsa_contribution_limits.py,
test_nyc_income_tax_elimination_credit_indexing.py and test_or_ctc_sunset.py)
compare the projections with the cost-of-living helpers the retired
hand-coded extensions used.
"""

import math
import numbers
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional, Union

import pytest
from hypothesis import given, settings, strategies as st
from policyengine_core.parameters import Parameter, UpratingRule, read_uprating
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.parameters.operations.uprate_parameters import project_from_base

from policyengine_us.parameter_calculations.price_indexes import (
    get_cpi_u_average_for_12_months_ending_august,
    get_irs_cola,
    get_irs_cpi,
)
from policyengine_us.system import system

PARAMETERS = system.parameters
LAST_YEAR = 2100
SD = PARAMETERS.gov.irs.deductions.standard.amount
LTC = PARAMETERS.gov.irs.deductions.itemized.medical.long_term_care_premium_limit
CTC = PARAMETERS.gov.irs.credits.ctc


def _rule(parameter):
    """``parameter``'s uprating in core's four-part structure, as
    ``UpratingRule.to_dict`` gives it, whichever form its file writes; None
    when it has no uprating or core calculates it."""
    uprating = parameter.metadata.get("uprating")
    if uprating is None:
        return None
    rule = read_uprating(uprating, parameter=parameter).rule
    return rule.to_dict() if isinstance(rule, UpratingRule) else None


def _only_shown_from_parent(parameter):
    """Whether ``parameter`` carries its parent's uprating block only for
    display. The state median incomes' folder states growth without
    ``propagate_metadata_to_children``, so core grows none of its amounts
    from it, though the build copies its metadata to them."""
    parent = get_parameter(PARAMETERS, parameter.name.rsplit(".", 1)[0])
    return parent.metadata.get("uprating") == parameter.metadata.get(
        "uprating"
    ) and not parent.metadata.get("propagate_metadata_to_children", False)


def _base_mode_parameters():
    return [
        parameter
        for parameter in PARAMETERS.get_descendants()
        if isinstance(parameter, Parameter)
        and isinstance((_rule(parameter) or {}).get("grow_from"), dict)
        and not _only_shown_from_parent(parameter)
    ]


BASE_MODE_PARAMETERS = _base_mode_parameters()
BASE_MODE_IDS = [parameter.name for parameter in BASE_MODE_PARAMETERS]

NYC_THRESHOLDS = "gov.local.ny.nyc.tax.income.credits.income_tax_elimination"
ROTH_IRA_START = (
    "gov.irs.gross_income.retirement_contributions.roth_ira.phase_out.start"
)
ROTH_IRA_BASES = {
    "SINGLE": 95_000,
    "HEAD_OF_HOUSEHOLD": 95_000,
    "JOINT": 150_000,
    "SURVIVING_SPOUSE": 150_000,
}
ME_STFC_START = "gov.states.me.tax.income.credits.fairness.sales_tax.reduction.start"
UT_TAXPAYER = "gov.states.ut.tax.income.credits.taxpayer"
UT_THRESHOLD = f"{UT_TAXPAYER}.phase_out.threshold"
# Utah Code 59-10-1018(5)(a) indexes the (4)(a) single and (4)(b) head of
# household amounts; separate filers have single filing status ((1)(d)(ii)).
# (5)(c) sets the (4)(c) joint amount, which surviving spouses share
# ((1)(b)(ii)), at twice the adjusted single one.
MT_TUITION = "gov.states.mt.tax.income.subtractions.tuition"
NY_ITEMIZED_PHASE_OUT = "gov.states.ny.tax.income.deductions.itemized.phase_out"
NY_ITEMIZED_START = f"{NY_ITEMIZED_PHASE_OUT}.start"
NY_ITEMIZED_INDEX = f"{NY_ITEMIZED_PHASE_OUT}.cpi"
EITC_PHASE_OUT = "gov.irs.credits.eitc.phase_out"
# Washington's copy of the federal amounts.
WA_EITC_PHASE_OUT = (
    "gov.states.wa.tax.income.credits.working_families_tax_credit"
    ".federal_eitc.phase_out"
)
EITC_INVESTMENT_LIMIT = f"{EITC_PHASE_OUT}.max_investment_income"
WA_INVESTMENT_LIMIT = f"{WA_EITC_PHASE_OUT}.max_investment_income"
ME_STFC_STATUSES = (
    "SINGLE",
    "SEPARATE",
    "HEAD_OF_HOUSEHOLD",
    "JOINT",
    "SURVIVING_SPOUSE",
)


def test_base_mode_covers_the_statutory_amounts():
    names = set(BASE_MODE_IDS)
    expected = {
        *(
            f"gov.irs.deductions.standard.amount.{status}"
            for status in ME_STFC_STATUSES
        ),
        "gov.irs.credits.ctc.amount.base[0].amount",
        "gov.irs.credits.ctc.refundable.individual_max",
        "gov.irs.deductions.standard.dependent.amount",
        "gov.irs.deductions.standard.dependent.additional_earned_income",
        *(
            f"gov.irs.deductions.standard.aged_or_blind.amount.{status}"
            for status in ME_STFC_STATUSES
        ),
        "gov.irs.deductions.qbi.deduction_floor.amount[1].threshold",
        "gov.irs.deductions.qbi.deduction_floor.amount[1].amount",
        EITC_INVESTMENT_LIMIT,
        WA_INVESTMENT_LIMIT,
        "gov.irs.ald.educator_expense.cap",
        "gov.irs.gross_income.health_savings_account_contributions.limit.self_only",
        "gov.irs.gross_income.health_savings_account_contributions.limit.family",
        *(f"{ROTH_IRA_START}.{status}" for status in ROTH_IRA_BASES),
        "gov.states.or.tax.income.credits.ctc.amount",
        "gov.states.or.tax.income.credits.ctc.reduction.start",
        "gov.states.az.tax.income.deductions.standard.amount.SINGLE",
        "gov.states.az.tax.income.deductions.standard.amount.SEPARATE",
        "gov.states.az.tax.income.deductions.standard.amount.HEAD_OF_HOUSEHOLD",
        "gov.states.az.tax.income.deductions.standard.amount.JOINT",
        *(f"{ME_STFC_START}.{status}" for status in ME_STFC_STATUSES),
        f"{UT_TAXPAYER}.personal_exemption",
        *(f"{UT_THRESHOLD}.{status}" for status in ME_STFC_STATUSES),
        f"{MT_TUITION}.cap",
        f"{MT_TUITION}.joint_cap",
        *(f"{NY_ITEMIZED_START}.{status}" for status in ME_STFC_STATUSES),
        *(
            "gov.irs.deductions.itemized.medical.long_term_care_premium_limit"
            f"[{bracket}].amount"
            for bracket in range(5)
        ),
        "gov.usda.snap.asset_test.limit.standard",
        "gov.usda.snap.asset_test.limit.elderly_disabled",
    }
    assert expected <= names, expected - names
    nyc = {name for name in names if name.startswith(NYC_THRESHOLDS)}
    # Two tables of 7 brackets and three of 8, amounts only.
    assert len(nyc) == 2 * 7 + 3 * 8
    assert all(name.endswith(".amount") for name in nyc)
    assert names == expected | nyc


def _at(period):
    """The instant a base period names: January 1 of a year, or a date (core's
    YAML loader keeps an unquoted date as its string)."""
    if isinstance(period, str):
        return period
    return f"{period}-01-01"


def _spec(parameter):
    """Index, base period, base value, rounding and floor of a parameter."""
    rule = _rule(parameter)
    base = rule["grow_from"]["base"]
    period = base["period"]
    value = base.get("value")
    if value is None:
        value = parameter(_at(period))
    index = get_parameter(PARAMETERS, rule["index"]["parameter"])
    floor = rule.get("limits", {}).get("minimum") == "base"
    return index, period, value, rule.get("rounding"), floor


def _last_stated_year(parameter):
    return max(
        int(value.instant_str[:4])
        for value in parameter.values_list
        if value.file_path is not None
    )


def _projected_years(parameter):
    return range(_last_stated_year(parameter) + 1, LAST_YEAR + 1)


def _projection(base, index_at_year, index_at_base, rounding, floor):
    """One projection from recorded decimals; no snap or precision guessing."""
    if math.isinf(base):
        return float(base)
    if rounding is None:
        ratio = index_at_year / index_at_base
        return float(base * (max(ratio, 1.0) if floor else ratio))
    ratio = _exact(index_at_year) / _exact(index_at_base)
    if floor:
        ratio = max(ratio, Fraction(1))
    step = _exact(rounding["interval"])
    intervals = _exact(base) * (ratio - 1) / step
    whole, remainder = divmod(intervals.numerator, intervals.denominator)
    kind = rounding["type"]
    if kind == "upwards":
        whole += bool(remainder)
    elif kind == "nearest":
        whole += 2 * remainder >= intervals.denominator
    else:
        assert kind == "downwards", kind
    return float(_exact(base) + whole * step)


@pytest.mark.parametrize("parameter", BASE_MODE_PARAMETERS, ids=BASE_MODE_IDS)
def test_projections_keep_the_base_mode_invariants(parameter):
    index, period, base, rounding, floor = _spec(parameter)
    years = list(_projected_years(parameter))
    assert years, parameter.name
    # Start from the last stated year, so the step from the last IRS or CBO
    # value to the first projected value is checked too.
    last_stated = f"{_last_stated_year(parameter)}-01-01"
    previous_value, previous_index = parameter(last_stated), index(last_stated)
    for year in years:
        value = parameter(f"{year}-01-01")
        if rounding is not None:
            steps = (value - base) / rounding["interval"]
            assert steps == pytest.approx(round(steps), abs=1e-9), year
        if floor:
            assert value >= base, year
        current_index = index(f"{year}-01-01")
        if previous_index is not None and current_index >= previous_index:
            assert value >= previous_value, year
        previous_value, previous_index = value, current_index
    # Projections hold their value after the index's last date, which is
    # January 1, 2100 for most indices and October 1, 2100 for SNAP's.
    assert parameter(f"{LAST_YEAR + 50}-01-01") == parameter(f"{LAST_YEAR}-12-31")


@pytest.mark.parametrize("parameter", BASE_MODE_PARAMETERS, ids=BASE_MODE_IDS)
def test_projections_match_the_formula_from_the_index(parameter):
    index, period, base, rounding, floor = _spec(parameter)
    for year in _projected_years(parameter):
        expected = _projection(
            base, index(f"{year}-01-01"), index(_at(period)), rounding, floor
        )
        actual = parameter(f"{year}-01-01")
        if rounding is None:
            assert actual == pytest.approx(expected, rel=1e-12), year
        else:
            assert actual == expected, year


# (c) The statute, read independently of the metadata. Each row gives the
# index, the base amount, the base period in the index's own periods, whether
# the statute floors the adjustment at zero ("the percentage (if any) by
# which"), and how it rounds the increase. Each index holds at period Y the
# price level of calendar year Y - 1 (for the medical care index, August of
# Y - 1; for Oregon's, period 2023 holds the second quarter of 2022), so a
# statute's base year B is period B + 1. The SNAP index instead changes each
# October 1, to the preceding June's CPI-U, so its base period is a date.


@dataclass(frozen=True)
class Statute:
    citation: str
    index: str
    # None: the base is the parameter's own value at the base period.
    base: Optional[float]
    # A year (January 1), or a date for an index that changes mid-year.
    period: Union[int, str]
    floor: bool
    # "downwards", "upwards" or "nearest"; None for no rounding.
    rounding: Optional[str]
    interval: Optional[int]


IRS_UPRATING = "gov.irs.uprating"
IRS_C_CPI_U = "gov.irs.indexing.c_cpi_u"
# 1(f)(3)(A): "the percentage (if any) by which" the C-CPI-U exceeds its
# base-year level, so every 1(f)(3) amount floors the adjustment.
SD_SINGLE = Statute(
    # 63(c)(7)(A)(ii) puts $15,750 in 63(c)(2)(C); (7)(B)(ii) indexes it with
    # 2024 as the base year, increases rounded to the next lowest $50.
    "26 U.S.C. 63(c)(7)(A)(ii), (B)(ii)",
    IRS_UPRATING,
    15_750,
    2025,
    True,
    "downwards",
    50,
)
SD_JOINT = Statute(
    # 63(c)(2)(A): 200% of the 63(c)(2)(C) amount. Doubling both $15,750 and
    # the $50 interval gives twice the single amount in every year.
    "26 U.S.C. 63(c)(2)(A), (7)(A)(ii), (B)(ii)",
    IRS_UPRATING,
    2 * 15_750,
    2025,
    True,
    "downwards",
    2 * 50,
)
LTC_INDEX = "gov.irs.indexing.medical_care_c_cpi_u"
LTC_CITATION = "26 U.S.C. 213(d)(10)(A), (B)"
NYC_INDEX = f"{NYC_THRESHOLDS}.cpi"
OR_INDEX = "gov.states.or.tax.income.credits.ctc.cpi"
AZ_SD = "gov.states.az.tax.income.deductions.standard.amount"
UT_INDEX = f"{UT_TAXPAYER}.cpi"
SNAP_LIMIT = "gov.usda.snap.asset_test.limit"
SNAP_INDEX = "gov.usda.snap.uprating"
# 7 U.S.C. 2014(g)(1)(B)(i): from October 1, 2008, each October 1 the
# (g)(1)(A) amounts are adjusted for the CPI-U over the 12 months ending the
# preceding June and rounded down to a $250 increment; (B)(ii) bases each
# adjustment on the unrounded amount, so every year's amount is the base
# times June CPI-U over June 2007 CPI-U. No "(if any)", so no floor.
SNAP_JUNE_2007 = "2007-10-01"
MT_TUITION_INDEX = f"{MT_TUITION}.cpi"
STATUTE = {
    "gov.irs.deductions.standard.amount.SINGLE": SD_SINGLE,
    # 63(c)(2)(C), "any other case", covers separate returns too.
    "gov.irs.deductions.standard.amount.SEPARATE": SD_SINGLE,
    "gov.irs.deductions.standard.amount.JOINT": SD_JOINT,
    "gov.irs.deductions.standard.amount.SURVIVING_SPOUSE": SD_JOINT,
    "gov.irs.deductions.standard.amount.HEAD_OF_HOUSEHOLD": Statute(
        "26 U.S.C. 63(c)(7)(A)(i), (B)(ii)",
        IRS_UPRATING,
        23_625,
        2025,
        True,
        "downwards",
        50,
    ),
    # A.R.S. 43-1041(A) sets Arizona's amounts to the federal 2025 ones, and
    # 43-1041(H) indexes them "in the same manner in which the federal basic
    # standard deduction is adjusted for inflation pursuant to section 63".
    **{
        f"{AZ_SD}.{status}": Statute(
            "A.R.S. 43-1041(A), (H)",
            IRS_UPRATING,
            base,
            2025,
            True,
            "downwards",
            interval,
        )
        for status, base, interval in [
            ("SINGLE", 15_750, 50),
            ("SEPARATE", 15_750, 50),
            ("HEAD_OF_HOUSEHOLD", 23_625, 50),
            # Twice the single amount, as in 26 U.S.C. 63(c)(2)(A).
            ("JOINT", 2 * 15_750, 2 * 50),
        ]
    },
    # 24(h)(2) $2,200; 24(i)(2) base year 2024; 24(i)(3) next lowest $100.
    "gov.irs.credits.ctc.amount.base[0].amount": Statute(
        "26 U.S.C. 24(h)(2), (i)(2)-(3)",
        IRS_UPRATING,
        2_200,
        2025,
        True,
        "downwards",
        100,
    ),
    # 24(h)(5)(A) $1,400; 24(i)(1) base year 2017; 24(i)(3) next lowest $100.
    "gov.irs.credits.ctc.refundable.individual_max": Statute(
        "26 U.S.C. 24(h)(5)(A), (i)(1), (i)(3)",
        IRS_UPRATING,
        1_400,
        2018,
        True,
        "downwards",
        100,
    ),
    # 213(d)(10)(A)'s 1997 amounts; (B)(ii) compares August of the preceding
    # year with August 1996, "the percentage (if any)"; (B)(i) rounds each
    # increase to the nearest $10.
    **{
        "gov.irs.deductions.itemized.medical.long_term_care_premium_limit"
        f"[{bracket}].amount": Statute(
            LTC_CITATION, LTC_INDEX, base, 1997, True, "nearest", 10
        )
        for bracket, base in enumerate((200, 375, 750, 2_000, 2_500))
    },
    # 63(c)(5)(A) $500 and (B) $250; 63(c)(4)(B)(i) base year 1987 and
    # (ii) 1997; 63(c)(4) rounds increases to the next lowest $50.
    "gov.irs.deductions.standard.dependent.amount": Statute(
        "26 U.S.C. 63(c)(4)(B)(i), (c)(5)(A)",
        IRS_C_CPI_U,
        500,
        1988,
        True,
        "downwards",
        50,
    ),
    "gov.irs.deductions.standard.dependent.additional_earned_income": Statute(
        "26 U.S.C. 63(c)(4)(B)(ii), (c)(5)(B)",
        IRS_C_CPI_U,
        250,
        1998,
        True,
        "downwards",
        50,
    ),
    # 63(f) $750 for unmarried filers and $600 for others, base year 1987,
    # increases rounded to the next lowest $50.
    **{
        f"gov.irs.deductions.standard.aged_or_blind.amount.{status}": Statute(
            "26 U.S.C. 63(f)", IRS_C_CPI_U, amount, 1988, True, "downwards", 50
        )
        for amount, statuses in (
            (750, ("SINGLE", "HEAD_OF_HOUSEHOLD")),
            (600, ("JOINT", "SEPARATE", "SURVIVING_SPOUSE")),
        )
        for status in statuses
    },
    # 199A(i) $1,000 income test and $400 deduction, base year 2025, nearest $5.
    "gov.irs.deductions.qbi.deduction_floor.amount[1].threshold": Statute(
        "26 U.S.C. 199A(i)", IRS_UPRATING, 1_000, 2026, True, "nearest", 5
    ),
    "gov.irs.deductions.qbi.deduction_floor.amount[1].amount": Statute(
        "26 U.S.C. 199A(i)", IRS_UPRATING, 400, 2026, True, "nearest", 5
    ),
    # 32(i)(1) $10,000 for 2021, whose index value covers calendar year 2020;
    # 32(j)(2)(B) next lowest $50. Washington copies the federal limit.
    **{
        name: Statute(
            "26 U.S.C. 32(i)(1), (j)", IRS_UPRATING, 10_000, 2021, True, "downwards", 50
        )
        for name in (EITC_INVESTMENT_LIMIT, WA_INVESTMENT_LIMIT)
    },
    # 62(a)(2)(D) $250; 62(d)(3) base year 2014, nearest $50.
    "gov.irs.ald.educator_expense.cap": Statute(
        "26 U.S.C. 62(a)(2)(D), (d)(3)",
        IRS_C_CPI_U,
        250,
        2015,
        True,
        "nearest",
        50,
    ),
    # 408A(c)(3)(B)(ii) $95,000 and $150,000; (D) base year 2005, nearest
    # $1,000. The IRS gives heads of household the lower range and surviving
    # spouses the joint one.
    **{
        f"{ROTH_IRA_START}.{status}": Statute(
            "26 U.S.C. 408A(c)(3)(B)(ii), (D)",
            IRS_C_CPI_U,
            base,
            2006,
            True,
            "nearest",
            1_000,
        )
        for status, base in ROTH_IRA_BASES.items()
    },
    # 223(b)(2) $2,250 and $4,500; 223(g)(1) base year 1997 on 12 months
    # ending March 31; 223(g)(2) nearest $50.
    "gov.irs.gross_income.health_savings_account_contributions.limit.self_only": (
        Statute(
            "26 U.S.C. 223(b)(2)(A), (g)",
            "gov.irs.indexing.hsa_c_cpi_u",
            2_250,
            1998,
            True,
            "nearest",
            50,
        )
    ),
    "gov.irs.gross_income.health_savings_account_contributions.limit.family": (
        Statute(
            "26 U.S.C. 223(b)(2)(B), (g)",
            "gov.irs.indexing.hsa_c_cpi_u",
            4_500,
            1998,
            True,
            "nearest",
            50,
        )
    ),
    # ORS 315.273(3)(a) $1,000 and $25,000; (5)(b) "the percentage (if any)"
    # over the second quarter of 2022; (5)(d) next lower multiple of $50.
    "gov.states.or.tax.income.credits.ctc.amount": Statute(
        "ORS 315.273(3)(a), (5)", OR_INDEX, 1_000, 2023, True, "downwards", 50
    ),
    "gov.states.or.tax.income.credits.ctc.reduction.start": Statute(
        "ORS 315.273(3)(a), (5)", OR_INDEX, 25_000, 2023, True, "downwards", 50
    ),
    # These Maine rows specify the model's projection, not the statute's
    # formula. 36 M.R.S. 5403(5)(C) indexes the 5213-A(4) thresholds from June
    # 2015 by Maine's chained CPI for the 12 months ending June 30, and 5403's
    # closing paragraph rounds down to $50. The model has no Maine index, so it
    # projects from the 2025 amounts Maine Revenue Services published with
    # gov.irs.uprating, as main did before the explicit 2026 values. SEPARATE
    # is a zero placeholder: 5213-A(6)(A) excludes married taxpayers filing
    # separate returns.
    **{
        f"{ME_STFC_START}.{status}": Statute(
            "36 M.R.S. 5213-A(4), 5403(5)(C)",
            IRS_UPRATING,
            None,
            2025,
            False,
            "downwards",
            50,
        )
        for status in ME_STFC_STATUSES
    },
    # Utah Code 59-10-1018(6)(a)-(c): the (1)(g) $1,750 personal exemption,
    # increased by "the percentage by which" the CPI for the preceding
    # calendar year exceeds the CPI for calendar year 2020, rounded to the
    # nearest whole dollar, with the CPI as 26 U.S.C. 1(f)(4)-(5) define it.
    f"{UT_TAXPAYER}.personal_exemption": Statute(
        "Utah Code 59-10-1018(1)(g), (6)", UT_INDEX, 1_750, 2021, True, "nearest", 1
    ),
    # 59-10-1018(5)(a)-(b), (d): the (4)(a) $15,095 and (4)(b) $22,643, which
    # the commission shall "increase or decrease" by the percentage difference
    # between the same two CPIs, so no floor; nearest whole dollar. (5)(c)
    # sets the joint amount at twice the adjusted single one, so doubling both
    # the single base and its $1 interval gives it in every year.
    **{
        f"{UT_THRESHOLD}.{status}": Statute(
            "Utah Code 59-10-1018(4)(a)-(b), (5)",
            UT_INDEX,
            base,
            2021,
            False,
            "nearest",
            interval,
        )
        for status, base, interval in [
            ("SINGLE", 15_095, 1),
            ("SEPARATE", 15_095, 1),
            ("HEAD_OF_HOUSEHOLD", 22_643, 1),
            ("JOINT", 2 * 15_095, 2),
            ("SURVIVING_SPOUSE", 2 * 15_095, 2),
        ]
    },
    # (g)(1)(A): $2,000, and $3,000 for a household with an elderly or
    # disabled member.
    **{
        f"{SNAP_LIMIT}.{name}": Statute(
            "7 U.S.C. 2014(g)(1)",
            SNAP_INDEX,
            base,
            SNAP_JUNE_2007,
            False,
            "downwards",
            250,
        )
        for name, base in [("standard", 2_000), ("elderly_disabled", 3_000)]
    },
    # MCA 15-30-2120(5)(a) $4,500 and $9,000 (joint return); (11) multiplies
    # them for each tax year after 2025 by the CPI-U for June of the previous
    # tax year over June 2024, with no floor, rounded to the nearest $100.
    f"{MT_TUITION}.cap": Statute(
        "MCA 15-30-2120(5)(a), (11)",
        MT_TUITION_INDEX,
        4_500,
        2025,
        False,
        "nearest",
        100,
    ),
    f"{MT_TUITION}.joint_cap": Statute(
        "MCA 15-30-2120(5)(a), (11)",
        MT_TUITION_INDEX,
        9_000,
        2025,
        False,
        "nearest",
        100,
    ),
    # NY Tax Law 615(a) retains pre-TCJA 26 U.S.C. 68(b): 2013 base amounts
    # ($250k single, $275k HoH, $300k joint/surviving spouse) indexed by the
    # 68(b)(2) CPI ratio (floor 1.0), rounded down to the next $50; separate
    # is half of the adjusted joint threshold, so halving both the joint base
    # and its $50 interval gives it in every year.
    **{
        f"{NY_ITEMIZED_START}.{status}": Statute(
            "NY Tax Law 615(a); pre-TCJA 26 U.S.C. 68(b)",
            NY_ITEMIZED_INDEX,
            base,
            2013,
            True,
            "downwards",
            50,
        )
        for status, base in [
            ("SINGLE", 250_000),
            ("HEAD_OF_HOUSEHOLD", 275_000),
            ("JOINT", 300_000),
            ("SURVIVING_SPOUSE", 300_000),
        ]
    },
    f"{NY_ITEMIZED_START}.SEPARATE": Statute(
        "NY Tax Law 615(a); pre-TCJA 26 U.S.C. 68(b)(1)(D)",
        NY_ITEMIZED_INDEX,
        300_000 / 2,
        2013,
        True,
        "downwards",
        50 / 2,
    ),
}
# NY Tax Law 1310(h)(1)(B)(iii): each 2025 amount times one plus the
# percentage by which the CPI for the preceding year exceeds the 2024 CPI; no
# rounding. A CPI below its 2024 level exceeds it by no percentage, hence the
# floor. The 2025 amounts are the base.
NYC_STATUTE = Statute(
    "NY Tax Law 1310(h)(1)(B)(iii)", NYC_INDEX, None, 2025, True, None, None
)


def _statute(name):
    if name.startswith(NYC_THRESHOLDS):
        return NYC_STATUTE
    return STATUTE[name]


def _metadata_spec(statute):
    """The uprating the statute implies, in core's four-part structure: the
    index, the base it grows from, the rounding of the increase over the base,
    and the base as a minimum where the statute floors the adjustment."""
    base = {"period": statute.period}
    if statute.base is not None:
        base["value"] = statute.base
    spec = {"index": {"parameter": statute.index}, "grow_from": {"base": base}}
    if statute.rounding is not None:
        spec["rounding"] = {
            "type": statute.rounding,
            "interval": statute.interval,
            "applies_to": "increase",
        }
    if statute.floor:
        spec["limits"] = {"minimum": "base"}
    return spec


def test_the_statute_table_covers_every_base_mode_parameter():
    nyc = [name for name in BASE_MODE_IDS if name.startswith(NYC_THRESHOLDS)]
    assert set(BASE_MODE_IDS) == set(STATUTE) | set(nyc)


@pytest.mark.parametrize("parameter", BASE_MODE_PARAMETERS, ids=BASE_MODE_IDS)
def test_uprating_metadata_matches_the_statute(parameter):
    assert _rule(parameter) == _metadata_spec(_statute(parameter.name))


def _exact(value):
    if isinstance(value, numbers.Integral) and not isinstance(value, bool):
        return Fraction(int(value))
    return Fraction(repr(float(value)))


def _statutory_value(statute, base, year):
    """The single value required by the table's exact decimal rounding rule."""
    index = get_parameter(PARAMETERS, statute.index)
    rounding = (
        {"type": statute.rounding, "interval": statute.interval}
        if statute.rounding is not None
        else None
    )
    return _projection(
        base,
        index(f"{year}-01-01"),
        index(_at(statute.period)),
        rounding,
        statute.floor,
    )


@pytest.mark.parametrize("parameter", BASE_MODE_PARAMETERS, ids=BASE_MODE_IDS)
def test_projections_follow_the_statute_table(parameter):
    """Every projected year from 2028 to 2100 against the table's constants
    and the index the table names. Stated IRS and CBO values come first:
    the CTC's run to 2035, the refundable maximum's to 2034."""
    statute = _statute(parameter.name)
    base = statute.base
    if base is None:
        base = parameter(_at(statute.period))
    first = max(2028, _last_stated_year(parameter) + 1)
    for year in range(first, LAST_YEAR + 1):
        value = parameter(f"{year}-01-01")
        expected = _statutory_value(statute, base, year)
        if statute.rounding is None:
            assert value == pytest.approx(expected, rel=1e-12), year
        else:
            assert value == expected, (year, value, expected)


@pytest.mark.parametrize(
    "name, first",
    [
        ("gov.irs.deductions.standard.aged_or_blind.amount.SINGLE", 2018),
        ("gov.irs.deductions.standard.aged_or_blind.amount.HEAD_OF_HOUSEHOLD", 2018),
        # From 2019: the 2018 departure is in the back-tests below.
        ("gov.irs.deductions.standard.aged_or_blind.amount.JOINT", 2019),
        ("gov.irs.deductions.standard.aged_or_blind.amount.SEPARATE", 2019),
        ("gov.irs.deductions.standard.aged_or_blind.amount.SURVIVING_SPOUSE", 2019),
        ("gov.irs.deductions.qbi.deduction_floor.amount[1].threshold", 2026),
        # From 2023: the 2022 departure is in the back-tests below.
        (EITC_INVESTMENT_LIMIT, 2023),
        (WA_INVESTMENT_LIMIT, 2023),
    ],
)
def test_statute_table_gives_the_published_amounts_through_2027(name, first):
    """The back-tests below skip 2027, whose window lacks October 2025. These
    amounts match the IRS's in 2027 too, on the index the projections use. The
    $400 in 199A(i) is left out: the formula gives $410 for 2027, and the IRS
    published $415."""
    statute, parameter = STATUTE[name], get_parameter(PARAMETERS, name)
    for year in range(first, 2028):
        published = parameter(f"{year}-01-01")
        assert _statutory_value(statute, statute.base, year) == published, year


# Amounts that grow from the IRS's 2027 amount instead of the statute's base:
# 26 U.S.C. 32(b)(2) and (j)(1)(B)(i)-(ii), and 55(b)(1)(A) and (d)(3).
# Each row gives the base amount, the base period on gov.irs.indexing.c_cpi_u
# and the rounding interval ("nearest"). The model's index is about 0.2% below
# the one the IRS's 2027 amounts imply, so projecting from these bases would
# put 2028 below the growth of the IRS's 2027 amount: $50 below for the EITC
# start with children and $600 for the AMT threshold. These round to the
# nearest $10 or $100, so growing the published amount loses at most half an
# interval. Amounts rounded down to $50 lose up to a whole one, so those
# project from the base.
GROWN_FROM_PUBLISHED = {
    **{
        f"{phase_out}.{name}[{bracket}].amount": (base, period, 10)
        for phase_out in (EITC_PHASE_OUT, WA_EITC_PHASE_OUT)
        for name, bracket, base, period in (
            ("start", 0, 5_280, 1996),
            ("start", 1, 11_610, 1996),
            ("start", 2, 11_610, 1996),
            ("start", 3, 11_610, 1996),
            ("joint_bonus", 0, 5_000, 2009),
            ("joint_bonus", 1, 5_000, 2009),
        )
    },
    "gov.irs.income.amt.brackets[1].threshold": (175_000, 2012, 100),
}


@pytest.mark.parametrize("name", GROWN_FROM_PUBLISHED)
def test_growth_from_2027_differs_from_the_base_only_by_the_2027_gap(name):
    """For each year to 2100, compare growth from the IRS's 2027 amount with
    the projection from the statute's base. Scaling the base projection by the
    2027 gap gives the parameter's amount to within half a rounding interval,
    so no other error builds up over time."""
    base, period, interval = GROWN_FROM_PUBLISHED[name]
    parameter = get_parameter(PARAMETERS, name)
    index = get_parameter(PARAMETERS, IRS_C_CPI_U)

    def formula(year):
        return base * index(f"{year}-01-01") / index(f"{period}-01-01")

    # The base amounts give the IRS's 2015 to 2017 amounts. A joint bonus is
    # the difference of two rounded amounts, so it can be an interval off.
    for year in range(2015, 2018):
        assert abs(parameter(f"{year}-01-01") - formula(year)) <= interval, year
    published = parameter("2027-01-01")
    gap = published / formula(2027)
    assert 1 < gap < 1.004
    assert _last_stated_year(parameter) == 2027
    for year in range(2028, LAST_YEAR + 1):
        difference = parameter(f"{year}-01-01") - formula(year) * gap
        assert abs(difference) <= interval / 2 + 1e-6, year


def test_joint_standard_deduction_is_twice_the_single_amount_in_every_year():
    """63(c)(2)(A): the joint and surviving spouse amount is 200% of the (C)
    amount; (C), "any other case", covers single and separate filers alike,
    so SEPARATE equals SINGLE. 63(c)(7)(B)(ii) indexes only the (B) and (C)
    amounts, for head of household and single filers."""
    # 2015 is the first year amount.yaml states.
    for year in range(2015, LAST_YEAR + 1):
        period = f"{year}-01-01"
        single = SD.SINGLE(period)
        assert SD.JOINT(period) == 2 * single, year
        assert SD.SURVIVING_SPOUSE(period) == 2 * single, year
        assert SD.SEPARATE(period) == single, year


# Back-test: the printed amounts against the statute's formula, on the
# model's price series and the statute's window (the C-CPI-U averaged over
# the 12 months ending August 31, 1(f)(4) and (6)). A year whose window the
# series does not fully observe is skipped: the window helper gives a month
# with no observation the last value published before it, which the IRS
# never does.

CHAINED = PARAMETERS.gov.bls.cpi.c_cpi_u
CHAINED_MONTHS = {value.instant_str for value in CHAINED.values_list}
# February instants past the observations hold annual projection points.
LAST_OBSERVED_MONTH = max(
    instant for instant in CHAINED_MONTHS if not instant.endswith("-02-01")
)


def _window_observed(year):
    """Whether the series observes each month of the window for tax year
    ``year``: September of ``year - 2`` through August of ``year - 1``."""
    months = [f"{year - 2}-{month:02d}-01" for month in range(9, 13)] + [
        f"{year - 1}-{month:02d}-01" for month in range(1, 9)
    ]
    return all(
        month in CHAINED_MONTHS and month <= LAST_OBSERVED_MONTH for month in months
    )


def test_back_test_skips_only_the_unobserved_windows():
    """2026 reads Sep 2024-Aug 2025, all observed. c_cpi_u.yaml holds no
    October 2025 value, a month of the 2027 window."""
    assert all(_window_observed(year) for year in range(2013, 2027))
    assert not _window_observed(2027)


def _statutory_cola(year, base_year):
    """The 1(f)(3) adjustment for ``year`` as TCJA wrote it: the C-CPI-U
    over the base year's CPI-U times the 1(f)(3)(B) ratio.

    For tax years before 2018 the IRS divided the CPI-U by the CPI-U. The
    earned income addition and educator cap back-tests reach back to 2013
    and 2016, and recomputing those years with the CPI-U numerator gives the
    same rounded amounts ($350; $250), so the chained formula stands in for
    the older one there.
    """
    if base_year <= 2016:
        return get_irs_cola(PARAMETERS, year, base_year)
    numerator = get_irs_cpi(PARAMETERS, year - 1)
    denominator = get_irs_cpi(PARAMETERS, base_year)
    return max(numerator / denominator - 1, 0)


def _down(increase, interval):
    return math.floor(round(increase / interval, 9)) * interval


def _nearest(increase, interval):
    return round(round(increase / interval, 9)) * interval


# (label, parameter, base, base year, first year, last year, interval,
# rounding, {year: (printed, formula)} departures)
BACK_TESTS = [
    # 63(c)(7)(A)-(B) as TCJA enacted them: $12,000 and $18,000 from 2017.
    (
        "standard deduction single, TCJA",
        SD.SINGLE,
        12_000,
        2017,
        2018,
        2024,
        50,
        _down,
        {2022: (12_950, 12_900)},
    ),
    (
        "standard deduction head of household, TCJA",
        SD.HEAD_OF_HOUSEHOLD,
        18_000,
        2017,
        2018,
        2024,
        50,
        _down,
        {2020: (18_650, 18_600), 2021: (18_800, 18_850)},
    ),
    # As OBBBA amended them: $15,750 and $23,625 from 2024.
    (
        "standard deduction single",
        SD.SINGLE,
        15_750,
        2024,
        2025,
        2027,
        50,
        _down,
        {},
    ),
    (
        "standard deduction head of household",
        SD.HEAD_OF_HOUSEHOLD,
        23_625,
        2024,
        2025,
        2027,
        50,
        _down,
        # The printed 2026 increase, $525, is no multiple of $50.
        {2026: (24_150, 24_125)},
    ),
    # 24(i)(2): $2,200 from 2024; 24(h)(5) and (i)(1): $1,400 from 2017.
    (
        "child tax credit",
        CTC.amount.base.brackets[0].amount,
        2_200,
        2024,
        2025,
        2027,
        100,
        _down,
        {},
    ),
    (
        "child tax credit refundable maximum",
        CTC.refundable.individual_max,
        1_400,
        2017,
        2018,
        2027,
        100,
        _down,
        {},
    ),
    # 63(c)(4)(B): $500 from 1987 and $250 from 1997.
    (
        "dependent standard deduction floor",
        PARAMETERS.gov.irs.deductions.standard.dependent.amount,
        500,
        1987,
        2018,
        2027,
        50,
        _down,
        {},
    ),
    (
        "dependent standard deduction earned income addition",
        PARAMETERS.gov.irs.deductions.standard.dependent.additional_earned_income,
        250,
        1997,
        2013,
        2027,
        50,
        _down,
        {},
    ),
    # 63(f): $750 for unmarried filers and $600 for others, from 1987.
    (
        "additional standard deduction, unmarried",
        PARAMETERS.gov.irs.deductions.standard.aged_or_blind.amount.SINGLE,
        750,
        1987,
        2018,
        2027,
        50,
        _down,
        {},
    ),
    (
        "additional standard deduction, married",
        PARAMETERS.gov.irs.deductions.standard.aged_or_blind.amount.JOINT,
        600,
        1987,
        2018,
        2027,
        50,
        _down,
        # The formula's 2018 increase, $699.76, is just short of $700.
        {2018: (1_300, 1_250)},
    ),
    # 32(i)(1) and (j)(1)(B)(iii): $10,000 for 2021, from calendar year 2020.
    (
        "EITC investment income limit",
        PARAMETERS.gov.irs.credits.eitc.phase_out.max_investment_income,
        10_000,
        2020,
        2021,
        2027,
        50,
        _down,
        {2022: (10_300, 10_250)},
    ),
    # 62(d)(3): $250 from 2014, to the nearest $50.
    (
        "educator expense cap",
        PARAMETERS.gov.irs.ald.educator_expense.cap,
        250,
        2014,
        2016,
        2027,
        50,
        _nearest,
        {},
    ),
]


@pytest.mark.parametrize(
    "label, parameter, base, base_year, first, last, interval, rule, departures",
    BACK_TESTS,
    ids=[case[0] for case in BACK_TESTS],
)
def test_printed_amounts_against_the_statutory_formula(
    label, parameter, base, base_year, first, last, interval, rule, departures
):
    found = {}
    for year in range(first, last + 1):
        if not _window_observed(year):
            continue
        printed = parameter(f"{year}-01-01")
        formula = base + rule(base * _statutory_cola(year, base_year), interval)
        if printed != pytest.approx(formula, abs=1e-6):
            found[year] = (printed, formula)
    assert found == departures


@pytest.mark.parametrize(
    "name, base", [("standard", 2_000), ("elderly_disabled", 3_000)]
)
def test_printed_snap_resource_limits_against_the_statutory_formula(name, base):
    """Each fiscal year's limit as FNS printed it, FY2016 through FY2027 (the
    values limit.yaml states), against 7 U.S.C. 2014(g)(1)(B) on the model's
    June CPI-U. Every year matches, so base mode can project the limits."""
    limit = get_parameter(PARAMETERS, f"{SNAP_LIMIT}.{name}")
    index = get_parameter(PARAMETERS, SNAP_INDEX)
    june_2007 = index(SNAP_JUNE_2007)
    for year in range(2015, 2027):
        october = f"{year}-10-01"
        increase = base * (index(october) / june_2007 - 1)
        assert limit(october) == base + _down(increase, 250), year


def test_earned_income_addition_before_tcja_follows_the_cpi_u():
    """63(c)(5)(B)'s $250 under 63(c)(4)(B)(ii), before TCJA: 1(f)(3) then
    divided the CPI-U for the preceding calendar year by the CPI-U for 1997,
    each averaged over the 12 months ending August 31 (1(f)(4)). The amounts
    the IRS printed from 1998 ($250, $300 from 2006, $350 from 2013) match
    $250 plus that increase rounded down to $50 in every year, and agree
    with ``base.value`` at the 1998 base period."""
    addition = PARAMETERS.gov.irs.deductions.standard.dependent.additional_earned_income
    base = get_cpi_u_average_for_12_months_ending_august(PARAMETERS, 1997)
    for year in range(1998, 2018):
        numerator = get_cpi_u_average_for_12_months_ending_august(PARAMETERS, year - 1)
        cola = max(numerator / base - 1, 0)
        assert addition(f"{year}-01-01") == 250 + _down(250 * cola, 50), year
    assert addition("1997-01-01") is None


# The model's medical August-2016 splice, a projection convention,
# reproduces every 2027 limit in Rev. Proc.
# 2026-35 section 3.29; earlier printed limits depart by $5 to $30.
# Section 1(f)(3)(B)'s default uses all-items averages over the 12 months
# ending August 2016.
# This back-test compares IRS amounts with the chosen model projection.
LTC_BASES = (200, 375, 750, 2_000, 2_500)
# The $375 limits the IRS printed before 2027 end in 0, where the $375 plus
# an increase rounded to $10 ends in 5.
LTC_DEPARTURES = {
    200: {},
    375: {
        2013: (680, 685),
        2014: (700, 695),
        2015: (710, 715),
        2016: (730, 735),
        2017: (770, 765),
        2018: (780, 775),
        2019: (790, 785),
        2020: (810, 815),
        2021: (850, 845),
        2022: (850, 845),
        2023: (890, 895),
        2024: (880, 875),
        2025: (900, 905),
        2026: (930, 935),
    },
    750: {2021: (1_690, 1_680), 2022: (1_690, 1_700), 2025: (1_800, 1_810)},
    2_000: {
        2018: (4_160, 4_150),
        2019: (4_220, 4_210),
        2020: (4_350, 4_340),
        2021: (4_520, 4_490),
        2022: (4_510, 4_530),
        2024: (4_710, 4_680),
        2025: (4_810, 4_820),
    },
    2_500: {
        2018: (5_200, 5_190),
        2019: (5_270, 5_260),
        2021: (5_640, 5_610),
        2022: (5_640, 5_660),
        2024: (5_880, 5_850),
    },
}


@pytest.mark.parametrize("bracket, base", list(enumerate(LTC_BASES)))
def test_printed_long_term_care_limits_against_the_model_projection(bracket, base):
    index = PARAMETERS.gov.irs.indexing.medical_care_c_cpi_u
    amount = LTC.brackets[bracket].amount
    found = {}
    for year in range(2013, 2028):
        printed = amount(f"{year}-01-01")
        ratio = index(f"{year}-01-01") / index("1997-01-01")
        formula = base + _nearest(base * (ratio - 1), 10)
        if printed != pytest.approx(formula, abs=1e-6):
            found[year] = (printed, formula)
    assert found == LTC_DEPARTURES[base]
    assert 2027 not in found


@pytest.mark.parametrize(
    "base, index, interval, kind, expected",
    [
        (100, 1.0099999999995, 1, "downwards", 100),
        (100, 1.0100000000005, 1, "upwards", 102),
        (100, 1.01, 1, "downwards", 101),
        (100, 1.01, 1, "upwards", 101),
        (100, math.nextafter(1.005, 0), 1, "nearest", 100),
        (100, 1.005, 1, "nearest", 101),
        (100, math.nextafter(1.005, math.inf), 1, "nearest", 101),
        (100, 0.995, 1, "nearest", 100),
        (100, 0.985, 1, "nearest", 99),
        (375, 2.32, 10, "nearest", 875),
        (1400, 1.4, 10, "downwards", 1960),
    ],
)
def test_exact_projection_has_one_boundary_outcome(
    base, index, interval, kind, expected
):
    """Final core and independent oracle select the same single outcome."""
    rounding = {"interval": interval, "type": kind}
    assert _projection(base, index, 1, rounding, False) == expected
    assert project_from_base(base, index, 1, (interval, kind)) == expected


@pytest.mark.parametrize("floor", [False, True])
@pytest.mark.parametrize("base", [-math.inf, math.inf])
def test_projection_keeps_the_final_infinite_base_guard(base, floor):
    for rounding in (None, {"interval": 1, "type": "downwards"}):
        parsed = None if rounding is None else (1, "downwards")
        assert _projection(base, 1e-300, 1e300, rounding, floor) == base
        assert project_from_base(base, 1e-300, 1e300, parsed, floor) == base


@settings(max_examples=25, deadline=None)
@given(
    base=st.integers(min_value=1, max_value=10000),
    current=st.integers(min_value=1, max_value=20000),
    initial=st.integers(min_value=1, max_value=10000),
    interval=st.sampled_from([1, 10, 50, 100]),
    kind=st.sampled_from(["downwards", "upwards", "nearest"]),
    floor=st.booleans(),
)
def test_projection_oracle_agrees_and_adjacent_indices_are_monotone(
    base, current, initial, interval, kind, floor
):
    """Positive-base projections agree exactly and never fall as indices rise."""
    current /= 100
    initial /= 100
    indices = [math.nextafter(current, 0), current, math.nextafter(current, math.inf)]
    rounding = {"interval": interval, "type": kind}
    expected = [_projection(base, value, initial, rounding, floor) for value in indices]
    actual = [
        project_from_base(base, value, initial, (interval, kind), floor)
        for value in indices
    ]
    assert actual == expected
    assert actual == sorted(actual)
    if floor:
        assert all(value >= base for value in actual)
    for value in actual:
        assert (_exact(value) - _exact(base)) % _exact(interval) == 0
    # Unrounded projections retain the final engine's floating-point order.
    expected_unrounded = (
        base * max(current / initial, 1.0) if floor else base * (current / initial)
    )
    assert _projection(base, current, initial, None, floor) == expected_unrounded
    assert project_from_base(base, current, initial, None, floor) == expected_unrounded


# Utah taxpayer credit: Utah Code 59-10-1018(5) and (6) index the phase-out
# thresholds and the personal exemption by the CPI "as provided in Sections
# 1(f)(4) and 1(f)(5), Internal Revenue Code": the unchained CPI-U averaged
# over the 12 months ending August 31. Unlike the federal amounts, they do not
# use the C-CPI-U of 1(f)(6), which gov.irs.uprating holds.

UT = PARAMETERS.gov.states.ut.tax.income.credits.taxpayer
UT_CPI_U = PARAMETERS.gov.bls.cpi.cpi_u
# BLS CUUR0000SA0 (not seasonally adjusted) monthly values in cpi_u.yaml.
# Calendar year 2020 under 1(f)(4): September 2019 - August 2020.
UT_CPI_U_2020_WINDOW = (
    ("2019-09-01", "256.759"),
    ("2019-10-01", "257.346"),
    ("2019-11-01", "257.208"),
    ("2019-12-01", "256.974"),
    ("2020-01-01", "257.971"),
    ("2020-02-01", "258.678"),
    ("2020-03-01", "258.115"),
    ("2020-04-01", "256.389"),
    ("2020-05-01", "256.394"),
    ("2020-06-01", "257.797"),
    ("2020-07-01", "259.101"),
    ("2020-08-01", "259.918"),
)
# Calendar year 2026: September 2025 - August 2026. BLS published no October
# 2025 CPI; the model carries September's 324.800 into October.
UT_CPI_U_2026_WINDOW = (
    ("2025-09-01", "324.800"),
    ("2025-10-01", "324.800"),
    ("2025-11-01", "324.122"),
    ("2025-12-01", "324.054"),
    ("2026-01-01", "325.252"),
    ("2026-02-01", "326.785"),
    ("2026-03-01", "330.213"),
    ("2026-04-01", "333.020"),
    ("2026-05-01", "335.123"),
    ("2026-06-01", "333.952"),
    ("2026-07-01", "333.918"),
    ("2026-08-01", "334.980"),
)
# The windows sum to 3,092.650 and 3,951.019, so the tax year 2027 ratio is
# 3,951.019 / 3,092.650 = 1.2775513. Rounded to the nearest whole dollar:
#   $1,750 x 1.2775513 = $2,235.71 -> $2,236 (personal exemption)
#   $15,095 x 1.2775513 = $19,284.64 -> $19,285 (single and separate)
#   $22,643 x 1.2775513 = $28,927.59 -> $28,928 (head of household)
#   2 x $19,285 = $38,570 (joint and surviving spouse, (5)(c))
UT_2027 = {
    "personal_exemption": 2_236,
    "SINGLE": 19_285,
    "SEPARATE": 19_285,
    "HEAD_OF_HOUSEHOLD": 28_928,
    "JOINT": 38_570,
    "SURVIVING_SPOUSE": 38_570,
}


def test_ut_index_is_the_hand_computed_cpi_u_average():
    for window, total in (
        (UT_CPI_U_2020_WINDOW, Fraction("3092.650")),
        (UT_CPI_U_2026_WINDOW, Fraction("3951.019")),
    ):
        for month, value in window:
            if month != "2025-10-01":
                assert UT_CPI_U(month) == float(value), month
        assert sum(Fraction(value) for _, value in window) == total
    assert UT.cpi("2021-01-01") == pytest.approx(3_092.650 / 12, rel=1e-12)
    assert UT.cpi("2027-01-01") == pytest.approx(3_951.019 / 12, rel=1e-12)


def test_ut_2027_amounts_follow_the_hand_computation():
    assert UT.personal_exemption("2027-01-01") == UT_2027["personal_exemption"]
    for status in ("SINGLE", "SEPARATE", "HEAD_OF_HOUSEHOLD", "JOINT"):
        assert (
            getattr(UT.phase_out.threshold, status)("2027-01-01") == UT_2027[status]
        ), status
    assert (
        UT.phase_out.threshold.SURVIVING_SPOUSE("2027-01-01")
        == UT_2027["SURVIVING_SPOUSE"]
    )


def test_ut_joint_threshold_is_twice_the_single_threshold_in_every_year():
    """59-10-1018(5)(c): after rounding, the (4)(c) joint amount is twice the
    (4)(a) single amount; surviving spouses have joint filing status
    ((1)(b)(ii)) and separate filers single filing status ((1)(d)(ii))."""
    threshold = UT.phase_out.threshold
    for year in range(2021, LAST_YEAR + 1):
        period = f"{year}-01-01"
        single = threshold.SINGLE(period)
        assert threshold.JOINT(period) == 2 * single, year
        assert threshold.SURVIVING_SPOUSE(period) == 2 * single, year
        assert threshold.SEPARATE(period) == single, year


# Amounts the Utah State Tax Commission printed in the TC-40 instructions
# for 2022-2026. Each equals the statute's formula on the CPI-U index: base
# x CPI(Y - 1) / CPI(2020), rounded to the nearest whole dollar. A chained
# index would not reproduce them.
UT_PRINTED = {
    "personal_exemption": (
        1_750,
        {2022: 1_802, 2023: 1_941, 2024: 2_046, 2025: 2_111, 2026: 2_167},
    ),
    "SINGLE": (
        15_095,
        {2022: 15_548, 2023: 16_742, 2024: 17_652, 2025: 18_213, 2026: 18_696},
    ),
    "HEAD_OF_HOUSEHOLD": (
        22_643,
        {2022: 23_322, 2023: 25_114, 2024: 26_478, 2025: 27_320, 2026: 28_045},
    ),
}


@pytest.mark.parametrize("amount", sorted(UT_PRINTED))
def test_ut_printed_amounts_against_the_statutory_formula(amount):
    base, printed = UT_PRINTED[amount]
    statute = _statute(
        f"{UT_TAXPAYER}.personal_exemption"
        if amount == "personal_exemption"
        else f"{UT_THRESHOLD}.{amount}"
    )
    for year, value in printed.items():
        assert _statutory_value(statute, base, year) == value, (amount, year)


# The 2026 caps the Montana Department of Revenue published
# (revenue.mt.gov/news/recent-news/529-changes: "$9,200 and $4,600"). Each
# equals the statute's formula on the June CPI-U index: base x CPI-U(June
# 2025) / CPI-U(June 2024), rounded to the nearest $100.
MT_PRINTED = {"cap": (4_500, {2026: 4_600}), "joint_cap": (9_000, {2026: 9_200})}


@pytest.mark.parametrize("amount", sorted(MT_PRINTED))
def test_mt_printed_tuition_caps_against_the_statutory_formula(amount):
    base, printed = MT_PRINTED[amount]
    statute = _statute(f"{MT_TUITION}.{amount}")
    for year, value in printed.items():
        assert _statutory_value(statute, base, year) == value, (amount, year)

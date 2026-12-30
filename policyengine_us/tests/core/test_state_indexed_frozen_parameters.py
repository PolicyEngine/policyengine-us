"""Pin state parameters that were frozen by a misplaced (sibling-of-``values``)
``uprating:`` block, to explicit values from official published sources.

These parameters previously stopped at their last hand-entered year because the
``uprating:`` block sat beside ``values:`` (not under ``metadata:``) and was
silently discarded by the loader (see policyengine-us #8905). The fix adds
explicit dated entries from each state's official annual release. These tests
pin those dated parameter values directly.

Sources (one per state; see the parameter YAML ``reference`` blocks for the rest):
  * NE -- 2026 Nebraska Estimated Income Tax Rate Schedule (Form 1040N-ES,
    8-014-2025 Rev. 11-2025), page 5.
  * ME -- Maine Revenue Services 2026 Individual Income Tax Rate Schedules
    (rev. May 5, 2026) and the 2026 Estimated Tax Worksheet phase-out worksheets
    (rev. Dec. 2025).
  * RI -- RI Division of Taxation Advisory ADV 2025-22 (Nov. 3, 2025).
  * ND -- 2026 North Dakota Form ND-1ES tax rate schedules (SFN 28709,
    Dec. 2025), page 2.
  * NY -- Form IT-196-I "Table 1" applicable amounts, tax years 2024 and 2025,
    and former 26 U.S.C. 68(b)(1)(D) for married filing separately (half of adjusted joint).
"""

import pytest

from policyengine_us.system import system as SYSTEM


def _p(date):
    return SYSTEM.parameters(date)


# --- Nebraska: 2026 indexed bracket thresholds (Neb. Rev. Stat. 77-2715.03) ----
# brackets[1..3] map to the 3.51%/4.55%/4.55% breakpoints in the 2026 schedule.
NE_2026 = {
    "single": (4_130, 24_760, 39_900),
    "separate": (4_130, 24_760, 39_900),
    "head_of_household": (7_700, 39_620, 59_160),
    "joint": (8_250, 49_530, 79_800),
    "surviving_spouse": (8_250, 49_530, 79_800),
}


@pytest.mark.parametrize("status,thresholds", NE_2026.items())
def test_ne_2026_income_tax_brackets(status, thresholds):
    # Access the raw parameter tree (not parameters(date)) so the bracket scale is
    # not collapsed to an instant, then evaluate each threshold at the 2026 date.
    rates = getattr(SYSTEM.parameters.gov.states.ne.tax.income.rates, status)
    got = tuple(rates.brackets[i].threshold("2026-01-01") for i in (1, 2, 3))
    assert got == thresholds


# --- Maine: 2026 indexed rate-schedule thresholds (36 M.R.S. 5111 / 5403) ------
# brackets[1] = 6.75% start, brackets[2] = 7.15% start.
ME_MAIN_2026 = {
    "single": (27_400, 64_850),
    "separate": (27_400, 64_850),
    "head_of_household": (41_100, 97_300),
    "joint": (54_850, 129_750),
    "surviving_spouse": (54_850, 129_750),
}


@pytest.mark.parametrize("status,thresholds", ME_MAIN_2026.items())
def test_me_2026_income_tax_brackets(status, thresholds):
    main = getattr(SYSTEM.parameters.gov.states.me.tax.income.main, status)
    got = tuple(main.brackets[i].threshold("2026-01-01") for i in (1, 2))
    assert got == thresholds


# --- Maine: 2026 standard/itemized deduction phase-out start (36 M.R.S. 5124-C/5125)
ME_DED_PHASEOUT_2026 = {
    "SINGLE": 102_250,
    "SEPARATE": 102_250,
    "HEAD_OF_HOUSEHOLD": 153_400,
    "JOINT": 204_550,
    "SURVIVING_SPOUSE": 204_550,
}


@pytest.mark.parametrize("status,value", ME_DED_PHASEOUT_2026.items())
def test_me_2026_deduction_phaseout_start(status, value):
    start = _p("2026-01-01").gov.states.me.tax.income.deductions.phase_out.start
    assert start[status] == value


# --- Maine: 2026 personal exemption phase-out start (36 M.R.S. 5126-A / 5403) ---
ME_PE_PHASEOUT_2026 = {
    "SINGLE": 341_000,
    "SEPARATE": 204_575,
    "HEAD_OF_HOUSEHOLD": 375_050,
    "JOINT": 409_150,
    "SURVIVING_SPOUSE": 409_150,
}


@pytest.mark.parametrize("status,value", ME_PE_PHASEOUT_2026.items())
def test_me_2026_personal_exemption_phaseout_start(status, value):
    node = _p(
        "2026-01-01"
    ).gov.states.me.tax.income.deductions.personal_exemption.phaseout.start
    assert node[status] == value


# --- Rhode Island: 2026 standard deduction (R.I. Gen. Laws 44-30-2.6) ----------
RI_STD_2026 = {
    "SINGLE": 11_200,
    "JOINT": 22_400,
    "HEAD_OF_HOUSEHOLD": 16_800,
    "SEPARATE": 11_200,
    "SURVIVING_SPOUSE": 22_400,
}


@pytest.mark.parametrize("status,value", RI_STD_2026.items())
def test_ri_2026_standard_deduction(status, value):
    amount = _p("2026-01-01").gov.states.ri.tax.income.deductions.standard.amount
    assert amount[status] == value


def test_ri_2026_income_tax_parameters():
    p = _p("2026-01-01").gov.states.ri.tax.income
    rates = SYSTEM.parameters.gov.states.ri.tax.income.rate

    assert rates.brackets[1].threshold("2026-01-01") == 82_050
    assert rates.brackets[2].threshold("2026-01-01") == 186_450
    assert p.exemption.amount == 5_250
    assert p.exemption.reduction.start == 261_000
    assert p.exemption.reduction.increment == 7_450
    assert p.deductions.standard.phase_out.start == 261_000
    assert p.deductions.standard.phase_out.increment == 7_450


# --- North Dakota: 2026 indexed rate-schedule thresholds (N.D.C.C. 57-38-30.3)
# brackets[1] = 1.95% start, brackets[2] = 2.5% start.
ND_2026 = {
    "single": (49_575, 250_400),
    "joint": (82_800, 304_850),
    "surviving_spouse": (82_800, 304_850),
    "separate": (41_400, 152_425),
    "head_of_household": (66_400, 277_600),
}


@pytest.mark.parametrize("status,thresholds", ND_2026.items())
def test_nd_2026_income_tax_brackets(status, thresholds):
    rates = getattr(SYSTEM.parameters.gov.states.nd.tax.income.rates, status)
    got = tuple(rates.brackets[i].threshold("2026-01-01") for i in (1, 2))
    assert got == thresholds


# --- New York: 2024 and 2025 itemized-deduction phase-out applicable amount ----
# NY Tax Law 615 conforms to the pre-TCJA federal 26 U.S.C. 68 applicable amount.
NY_ITEMIZED_START = {
    "2024-01-01": {
        "SINGLE": 330_200,
        "JOINT": 396_250,
        "SURVIVING_SPOUSE": 396_250,
        "SEPARATE": 198_125,
        "HEAD_OF_HOUSEHOLD": 363_250,
    },
    "2025-01-01": {
        "SINGLE": 340_700,
        "JOINT": 408_850,
        "SURVIVING_SPOUSE": 408_850,
        # Former IRC § 68(b)(1)(D) takes half of the adjusted joint amount.
        "SEPARATE": 204_425,
        "HEAD_OF_HOUSEHOLD": 374_800,
    },
}


@pytest.mark.parametrize("date", list(NY_ITEMIZED_START))
def test_ny_itemized_phase_out_start(date):
    node = _p(date).gov.states.ny.tax.income.deductions.itemized.phase_out.start
    for status, value in NY_ITEMIZED_START[date].items():
        assert node[status] == value, f"{status} @ {date}"


def test_ny_itemized_phase_out_cpi_and_projected_uprating():
    import math
    from policyengine_us.system import system

    cpi = system.parameters.gov.states.ny.tax.income.deductions.itemized.phase_out.cpi
    assert cpi("2013-01-01") == pytest.approx(228.14941666666667, rel=1e-9)
    assert cpi("2025-01-01") == pytest.approx(310.955, abs=0.05)
    assert cpi("2026-01-01") == pytest.approx(319.205, abs=0.05)

    start = (
        system.parameters.gov.states.ny.tax.income.deductions.itemized.phase_out.start
    )
    base_cpi = cpi("2013-01-01")
    bases = {
        "SINGLE": 250_000,
        "JOINT": 300_000,
        "SURVIVING_SPOUSE": 300_000,
        "HEAD_OF_HOUSEHOLD": 275_000,
    }
    saw_odd_fifty_joint = False
    for year in range(2027, 2035):
        date = f"{year}-01-01"
        ratio = cpi(date) / base_cpi
        for status, base_amt in bases.items():
            expected = max(base_amt, math.floor(base_amt * ratio / 50) * 50)
            assert getattr(start, status)(date) == expected
        joint = start.JOINT(date)
        separate = start.SEPARATE(date)
        assert separate == joint / 2
        if joint % 100 == 50:
            saw_odd_fifty_joint = True
            assert separate % 50 == 25
    assert saw_odd_fifty_joint

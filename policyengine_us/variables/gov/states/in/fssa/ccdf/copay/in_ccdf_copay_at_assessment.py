from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def guideline_band(income, fpg, scale):
    # Each threshold is 0.0001 above the share whose whole-dollar top
    # precedes it. Round to cents before rounding half up at a tie.
    band = np.zeros_like(income, dtype=int)
    for threshold in scale.thresholds[1:]:
        share = round(threshold, 2)
        band_top = np.floor(np.round(fpg * share, 2) + 0.5)
        band += income >= band_top + 1
    return band


def copay_by_guideline_ratio(spm_unit, period, parameters):
    p = parameters(period).gov.states["in"].fssa.ccdf.copay
    # Income is floored at zero so a self-employment loss cannot produce a
    # negative copay.
    countable_income = max_(spm_unit("in_ccdf_countable_income", period), 0)
    fpg = spm_unit("in_ccdf_fpg", period)
    # The schedule prints whole dollars, and each band starts a dollar above
    # the last one's top. For two people, page 1 of the schedule of March 23,
    # 2025 prints $0 through $1,763 and then $1,764 through $1,921. So the
    # cents of the income don't pick the factor: $1,763.99 is still in the
    # first of those bands. Round to cents before dropping them so
    # floating-point noise can't take a dollar off.
    whole_dollar_income = np.floor(np.round(countable_income, 2))
    scale = p.fee_factor
    band = guideline_band(whole_dollar_income, fpg, scale)
    fee_factor = np.asarray(scale.amounts, dtype=countable_income.dtype)[band]
    # The schedule sets a weekly copay; convert it to a monthly amount.
    weekly_copay = countable_income * fee_factor
    return weekly_copay * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)


def projected_income(spm_unit, period, sources, income):
    """Restore cents before summing. A single annual cent can change bands."""
    entered = reported(spm_unit, "in_ccdf_countable_income", period)
    monthly = np.round(income.astype(np.float64), 2)
    if np.all(entered):
        return monthly
    person = spm_unit.members
    year = period.this_year
    minor = person("age", year) < 18
    annual_cents = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        # SSI is the only monthly source. Match the minor earnings
        # exclusion in in_ccdf_countable_income.
        when = period if source == "ssi" else year
        cents = np.rint(person(source, when).astype(np.float64) * 100)
        if source in ("employment_income", "self_employment_income"):
            cents = where(minor, 0, cents)
        annual_cents += cents * MONTHS_IN_YEAR if source == "ssi" else cents
    # Leave out relatives outside the family, as in_ccdf_gross_income does.
    outside = person("in_ccdf_is_outside_family", period)
    calculated = spm_unit.sum(where(outside, 0, annual_cents)) / (100 * MONTHS_IN_YEAR)
    return where(entered, monthly, calculated)


def table_copay(spm_unit, period, parameters):
    # A dated April assessment uses the new table with April's facts.
    effective = max(str(period.start), "2026-04-05")
    ccdf = parameters(effective).gov.states["in"].fssa.ccdf
    p = ccdf.copay
    countable_income = max_(spm_unit("in_ccdf_countable_income", period), 0)
    family_size = spm_unit("in_ccdf_family_size", period)
    band_starts = np.asarray(p.monthly_band_starts, dtype=float)
    row = min_(max_(family_size, 1), len(band_starts)) - 1
    band = (countable_income[:, None] >= band_starts[row]).sum(axis=1) - 1
    guideline_year = period.start.year - ccdf.income.fpg_year_lag
    # A table that changed since the start of the guideline year takes
    # precedence. Estimate only when Indiana still carries the older bands.
    before = parameters(f"{guideline_year - 1}-12-31").gov.states["in"].fssa.ccdf
    if p.monthly_band_starts == before.copay.monthly_band_starts:
        income = projected_income(
            spm_unit, period, ccdf.income.sources, countable_income
        )
        band = guideline_band(income, spm_unit("in_ccdf_fpg", period), p.fee_factor)
    program_year = spm_unit("in_ccdf_program_year", period)
    year_row = np.clip(program_year, 3, 10) - 3
    factors = np.vstack((p.fee_factor.amounts, p.fee_factors_year_4_and_later))
    fee_factor = factors[year_row, band]
    monthly_copay = countable_income * fee_factor * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    # The FPG scale still covers family sizes outside the published table.
    return where(
        (family_size >= 1) & (family_size <= len(band_starts)),
        monthly_copay,
        copay_by_guideline_ratio(spm_unit, period, parameters),
    )


class in_ccdf_copay_at_assessment(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF monthly copayment assessed under the current schedule"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44",
        # PDF pages 1-2
        "https://www.in.gov/fssa/carefinder/files/CCDFSlidingFeeSchedule_withCopays_2026.pdf#page=1",
        "https://web.archive.org/web/20250403065234/https://www.in.gov/fssa/carefinder/files/CCDFSlidingFeeSchedule_withCopays.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        return copay_by_guideline_ratio(spm_unit, period, parameters)

    def formula_2026_04_05(spm_unit, period, parameters):
        return table_copay(spm_unit, period, parameters)

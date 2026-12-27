from policyengine_us.model_api import *


def copay_by_guideline_ratio(spm_unit, period, parameters):
    p = parameters(period).gov.states["in"].fssa.ccdf.copay
    # Income is floored at zero so a self-employment loss cannot produce a
    # negative copay.
    countable_income = max_(spm_unit("in_ccdf_countable_income", period), 0)
    fpg = spm_unit("spm_unit_fpg", period)
    fpg_ratio = where(fpg > 0, countable_income / fpg, 0)
    # Use the Year 1–3 tier for the guideline-ratio approximation.
    fee_factor = p.fee_factor.calc(fpg_ratio)
    # The schedule sets a weekly copay; convert it to a monthly amount.
    weekly_copay = countable_income * fee_factor
    return weekly_copay * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)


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
    )

    def formula(spm_unit, period, parameters):
        return copay_by_guideline_ratio(spm_unit, period, parameters)

    def formula_2026_04_05(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.copay
        countable_income = max_(spm_unit("in_ccdf_countable_income", period), 0)
        family_size = spm_unit("spm_unit_size", period.this_year)
        band_starts = np.asarray(p.monthly_band_starts, dtype=float)
        row = min_(max_(family_size, 1), len(band_starts)) - 1
        band = (countable_income[:, None] >= band_starts[row]).sum(axis=1) - 1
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

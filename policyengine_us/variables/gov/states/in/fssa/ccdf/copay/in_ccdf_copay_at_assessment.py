from policyengine_us.model_api import *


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
    # Each top is the nearest dollar of its share of the guideline. Each
    # threshold sits 0.0001 above the share it follows, so round it to a
    # whole percent. Round the top to cents first so floating-point noise
    # can't move a tie. Use the Year 1–3 tier.
    scale = p.fee_factor
    fee_factor = np.full_like(countable_income, scale.amounts[0])
    for threshold, factor in zip(scale.thresholds[1:], scale.amounts[1:]):
        share = round(threshold, 2)
        band_top = np.floor(np.round(fpg * share, 2) + 0.5)
        fee_factor = where(whole_dollar_income > band_top, factor, fee_factor)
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
        "https://web.archive.org/web/20250403065234/https://www.in.gov/fssa/carefinder/files/CCDFSlidingFeeSchedule_withCopays.pdf#page=1",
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

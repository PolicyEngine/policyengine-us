from policyengine_us.model_api import *
from policyengine_core.periods import instant
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    is_enrolled,
)


def _rounded_tier_amount(scale, income_cents, monthly_fpg, size_11_180_bound):
    amount = np.full_like(monthly_fpg, scale.amounts[0])
    for threshold, bracket_amount in zip(scale.thresholds[1:], scale.amounts[1:]):
        bound = np.floor(monthly_fpg * threshold + 0.5)
        bound = where(
            (threshold == 1.8) & (size_11_180_bound > 0), size_11_180_bound, bound
        )
        amount = where(income_cents > bound * 100, bracket_amount, amount)
    return amount


class ks_ccap_family_share(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Kansas CCAP family share deduction"
    definition_period = MONTH
    documentation = (
        "Use the F-1 schedule in effect for the benefit month. An assessed "
        "share can cap the new amount during an ongoing guaranteed eligibility "
        "period. From July 2021, use rounded dollar tier bounds with cent "
        "increments, including the published May 2026 size-11 boundary."
    )
    defined_for = "ks_ccap_eligible"
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7540.htm",
        "https://content.dcf.ks.gov/ees/KEESM/Appendix/F-1MonthlyFamilyIncomeandFamilyShareDeductionSchedule.pdf",
        "https://content.dcf.ks.gov/ees/KEESM/Implem_Memo/2026_05_01_ccfpl_increase.html",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ks.dcf.ccap.family_share
        income = spm_unit("ks_ccap_countable_income", period)
        size = spm_unit("ks_ccap_family_size", period)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # CCAP requires a child, so the schedule starts at a family of 2;
        # families larger than the F-1 maximum use the largest column's values.
        capped_size = min_(size, p.max_family_size)
        # Use the poverty guideline adopted by the F-1 schedule.
        projected_year = period.start.year - (period.start.month < p.projection_month)
        fpg_year = max_(p.fpg_year, projected_year)
        annual_fpg = fpg(capped_size, state_group, f"{fpg_year}-01-01", parameters)
        monthly_fpg = annual_fpg / MONTHS_IN_YEAR

        # The model uses next-cent tiers for the July 2021 fee structure onward.
        # May 2026 F-1 leaves $3,870.01–$3,870.09 unassigned for size 3.
        # Infer the fee for those amounts from the next-cent convention.
        uses_cent_boundaries = period.start >= instant("2021-07-01")
        size_11_180_bound = where(capped_size == 11, p.size_11_180_bound, 0)
        income_cents = np.floor(income.astype(np.float64) * 100 + 0.5)
        fpg_ratio = income / monthly_fpg
        tier_floor = where(
            uses_cent_boundaries,
            _rounded_tier_amount(
                p.tier_floor, income_cents, monthly_fpg, size_11_180_bound
            ),
            p.tier_floor.calc(fpg_ratio),
        )
        rate = where(
            uses_cent_boundaries,
            _rounded_tier_amount(p.rate, income_cents, monthly_fpg, size_11_180_bound),
            p.rate.calc(fpg_ratio),
        )
        tier_floor_bound = np.floor(tier_floor * monthly_fpg + 0.5)
        # Use the guideline-based fee base to reproduce the published size-11 fees.
        fee_base = tier_floor_bound + where(uses_cent_boundaries, 0.01, 0)
        deduction = np.floor(rate * fee_base + 0.5)
        # DCF's May 2016 note identifies the intended 2015 deduction.
        correction = p.correction_2015
        if correction.amount:
            in_band = (
                (size == correction.family_size)
                & (income_cents >= correction.lower * 100)
                & (income_cents <= correction.upper * 100)
            )
            deduction = where(in_band, correction.amount, deduction)

        share_cap = spm_unit("ks_ccap_family_share_cap", period)
        deduction = where(share_cap >= 0, min_(deduction, share_cap), deduction)
        # KEESM 7541 assesses the family share for income-eligible non-TANF clients.
        is_tanf = is_enrolled(spm_unit, period)
        return where(is_tanf, 0, deduction)

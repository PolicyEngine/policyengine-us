from policyengine_us.model_api import *


def _rounded_tier_amount(scale, income_cents, monthly_fpg):
    amount = np.full_like(monthly_fpg, scale.amounts[0])
    for threshold, bracket_amount in zip(scale.thresholds[1:], scale.amounts[1:]):
        bound = np.floor(monthly_fpg * threshold + 0.5)
        amount = where(income_cents > bound * 100, bracket_amount, amount)
    return amount


class ks_ccap_family_share(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Kansas CCAP family share deduction"
    definition_period = MONTH
    defined_for = "ks_ccap_eligible"
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7540.htm",
        "https://content.dcf.ks.gov/ees/KEESM/Appendix/F-1MonthlyFamilyIncomeandFamilyShareDeductionSchedule.pdf",
        "https://content.dcf.ks.gov/ees/KEESM/Implem_Memo/2026_05_01_ccfpl_increase.html",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ks.dcf.ccap.family_share
        income = spm_unit("ks_ccap_countable_income", period)
        size = spm_unit("spm_unit_size", period.this_year)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # CCAP requires a child, so the schedule starts at a family of 2;
        # families larger than the F-1 maximum use the largest column's values.
        capped_size = min_(size, p.max_family_size)
        # Use the poverty guideline adopted by the F-1 schedule.
        fpg_year = p.fpg_year or period.start.year
        p_fpg = parameters(f"{fpg_year}-01-01").gov.hhs.fpg
        annual_fpg = p_fpg.first_person[state_group] + p_fpg.additional_person[
            state_group
        ] * (capped_size - 1)
        monthly_fpg = annual_fpg / MONTHS_IN_YEAR

        # Each F-1 tier begins one cent above a rounded whole-dollar bound.
        # The size-11 180% tier uses the calculated guideline bound.
        income_cents = np.floor(income.astype(np.float64) * 100 + 0.5)
        fpg_ratio = income / monthly_fpg
        tier_floor = where(
            p.fpg_year,
            _rounded_tier_amount(p.tier_floor, income_cents, monthly_fpg),
            p.tier_floor.calc(fpg_ratio),
        )
        rate = where(
            p.fpg_year,
            _rounded_tier_amount(p.rate, income_cents, monthly_fpg),
            p.rate.calc(fpg_ratio),
        )
        tier_floor_bound = np.floor(tier_floor * monthly_fpg + 0.5)
        fee_base = tier_floor_bound + where(p.fpg_year, 0.01, 0)
        deduction = np.floor(rate * fee_base + 0.5)
        # KEESM 7541 assesses the family share for income-eligible non-TANF clients.
        is_tanf = spm_unit("is_tanf_enrolled", period)
        return where(is_tanf, 0, deduction)

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_countable_income import (
    monthly_income_limit,
)


class nh_ccap_cost_share(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Hampshire Child Care Scholarship Program weekly family cost share"
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_24-08_dated_01_24.htm",
    )

    def formula_2024(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.cost_share
        countable_income = spm_unit("nh_ccap_countable_income", period)
        size = spm_unit("spm_unit_size", period.this_year)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # The new poverty guideline applies from July 1.
        guideline_date = period.start.offset(-p.fpg_lag_months, MONTH)
        annual_fpg = fpg(size, state_group, guideline_date, parameters)

        annual_income = countable_income.astype(np.float64) * MONTHS_IN_YEAR
        fpg_ratio = where(annual_fpg > 0, annual_income / max_(annual_fpg, 1), 0)

        # Income at a published threshold stays in the lower step.
        thresholds = set(
            p.weekly_flat_amount.thresholds + p.income_share_rate.thresholds
        )
        for threshold in thresholds:
            limit = monthly_income_limit(annual_fpg * threshold, countable_income.dtype)
            fpg_ratio = where(
                countable_income <= limit, min_(fpg_ratio, threshold), fpg_ratio
            )

        income_share_rate = p.income_share_rate.calc(fpg_ratio, right=True)
        flat_amount = p.weekly_flat_amount.calc(fpg_ratio, right=True)
        return flat_amount + countable_income * income_share_rate / p.weeks_per_month

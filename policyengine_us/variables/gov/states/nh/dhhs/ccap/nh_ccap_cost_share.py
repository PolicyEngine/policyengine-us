from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_assistance_group_member import (
    assistance_group_size,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_countable_income import (
    annual_countable_income,
    monthly_income_and_override,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def nh_ccap_table_date(period, limit_lag_months):
    """He-C 6910.18(e) updates both tables on the latest July 1."""
    return (
        period.start.offset(-limit_lag_months, MONTH)
        .offset("first-of", YEAR)
        .offset(limit_lag_months, MONTH)
    )


def prior_cost_share(spm_unit, period, parameters, income):
    p = parameters("2023-12-31").gov.states.nh.dhhs.ccap.cost_share
    guideline = spm_unit("spm_unit_fpg", period)
    ratio = where(guideline > 0, income / guideline, 0)
    rate = p.income_share_rate.calc(ratio)
    return p.weekly_flat_amount.calc(ratio) + income * rate / p.weeks_per_month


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

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("nh_ccap_countable_income", period)
        return prior_cost_share(spm_unit, period, parameters, countable_income)

    def formula_2024(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.cost_share
        countable_income, supplied = monthly_income_and_override(
            spm_unit, period, parameters
        )
        size = assistance_group_size(spm_unit, period.this_year)
        state_group = spm_unit.household("state_group_str", period.this_year)
        guideline_date = nh_ccap_table_date(period, p.fpg_lag_months)
        annual_fpg = fpg(size, state_group, guideline_date, parameters)

        annual, precise = annual_countable_income(spm_unit, period, parameters)
        monthly_basis = supplied | ~precise
        monthly = where(monthly_basis, countable_income, annual / MONTHS_IN_YEAR)
        annual_income = where(monthly_basis, monthly * MONTHS_IN_YEAR, annual)
        fpg_ratio = where(annual_fpg > 0, annual_income / max_(annual_fpg, 1), 0)

        # Income at a published threshold stays in the lower step.
        thresholds = set(
            p.weekly_flat_amount.thresholds + p.income_share_rate.thresholds
        )
        for threshold in thresholds:
            limit = np.round(annual_fpg * threshold, 6)
            monthly_limit = (limit / MONTHS_IN_YEAR).astype(countable_income.dtype)
            # Split wages can sum to one float64 step above exact equality.
            below = where(
                monthly_basis,
                countable_income <= monthly_limit,
                annual <= np.nextafter(limit, np.inf),
            )
            fpg_ratio = where(below, min_(fpg_ratio, threshold), fpg_ratio)

        income_share_rate = p.income_share_rate.calc(fpg_ratio, right=True)
        flat_amount = p.weekly_flat_amount.calc(fpg_ratio, right=True)
        share = flat_amount + monthly * income_share_rate / p.weeks_per_month
        fallback = ~supplied & spm_unit(
            "nh_ccap_student_earnings_unsettled", period.this_year
        )
        if fallback.any():
            prior = prior_cost_share(spm_unit, period, parameters, countable_income)
            return where(fallback, prior, share)
        return share

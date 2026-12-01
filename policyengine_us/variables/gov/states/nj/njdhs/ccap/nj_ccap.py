from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.ccap.nj_ccap_maximum_weekly_benefit import (
    get_nj_ccap_provider_rate,
)


class nj_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Jersey CCAP benefit amount"
    definition_period = MONTH
    defined_for = "nj_ccap_eligible"
    reference = (
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_15%20CHILD%20CARE%20SERVICES.PDF#page=91",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=14",
    )

    def formula(spm_unit, period, parameters):
        weekly_rates = spm_unit.members("nj_ccap_maximum_weekly_benefit", period)
        return _calculate_payment(
            spm_unit, period, weekly_rates, WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )

    def formula_2025_03_01(spm_unit, period, parameters):
        person = spm_unit.members
        rates = parameters(period).gov.states.nj.njdhs.ccap.rates.monthly
        monthly_rates = get_nj_ccap_provider_rate(person, period, rates)
        eligible_child = person("nj_ccap_eligible_child", period)
        return _calculate_payment(spm_unit, period, monthly_rates * eligible_child)


def _calculate_payment(spm_unit, period, child_rates, rate_periods_per_month=1):
    copay = spm_unit("nj_ccap_copay", period)
    person = spm_unit.members
    # Reported care days or hours establish participation independently
    # of the missing-hours pricing fallback.
    weekly_hours = person("childcare_hours_per_week", period.this_year)
    daily_hours = person("childcare_hours_per_day", period.this_year)
    monthly_days = person("childcare_attending_days_per_month", period.this_year)
    weekly_days = person("childcare_days_per_week", period.this_year)
    in_care = (
        (weekly_hours > 0) | (daily_hours > 0) | (monthly_days > 0) | (weekly_days > 0)
    )
    maximum_monthly_benefit = (
        spm_unit.sum(child_rates * in_care) * rate_periods_per_month
    )
    pre_subsidy_childcare_expenses = spm_unit(
        "spm_unit_pre_subsidy_childcare_expenses", period
    )
    capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_benefit)
    return max_(capped_expenses - copay, 0)

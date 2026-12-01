from policyengine_us.model_api import *


class fl_sr(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Florida School Readiness program benefit"
    definition_period = MONTH
    defined_for = "is_fl_sr_eligible"
    reference = (
        "https://flrules.elaws.us/fac/6m-4.400",
        "https://www.flsenate.gov/laws/statutes/2025/1002.84",
        "https://www.flsenate.gov/Laws/Statutes/2025/1002.87",
        "https://flrules.elaws.us/fac/6m-4.500",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        daily_rate = person("fl_sr_max_daily_rate", period)
        attending_days = person("childcare_attending_days_per_month", period.this_year)
        is_eligible_child = person("is_fl_sr_child_eligible", period)
        monthly_expenses = person("pre_subsidy_childcare_expenses", period)
        capped_expenses = min_(monthly_expenses, daily_rate * attending_days)
        eligible_expenses = spm_unit.sum(where(is_eligible_child, capped_expenses, 0))
        copay = spm_unit("fl_sr_copay", period)
        return max_(eligible_expenses - copay, 0)

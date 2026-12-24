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
        "https://www.fldoe.org/file/20628/2025-2027CCDFStatePlan.pdf#page=68",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        daily_rate = person("fl_sr_max_daily_rate", period)
        attending_days = person("childcare_attending_days_per_month", period.this_year)
        # Rule 6M-4.500(1)(c)-(d), (2) uses daily records for the calendar
        # month. Bound each child's attendance before combining siblings.
        attending_days = min_(max_(attending_days, 0), period.days)
        is_eligible_child = person("is_fl_sr_child_eligible", period)
        # The CCDF State Plan pays the established rate for eligible care.
        scheduled_reimbursement = daily_rate * attending_days
        reimbursement = spm_unit.sum(
            where(is_eligible_child, scheduled_reimbursement, 0)
        )
        copay = spm_unit("fl_sr_copay", period)
        return max_(reimbursement - copay, 0)

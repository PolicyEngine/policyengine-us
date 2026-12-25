from policyengine_us.model_api import *


def fl_sr_scheduled_reimbursement(spm_unit, period):
    """Florida's scheduled rate times days attended, over the eligible children."""
    person = spm_unit.members
    daily_rate = person("fl_sr_max_daily_rate", period)
    attending_days = person("childcare_attending_days_per_month", period.this_year)
    # Rule 6M-4.500(1)(c)-(d), (2) uses daily records for the calendar
    # month. Bound each child's attendance before combining siblings.
    attending_days = min_(max_(attending_days, 0), period.days)
    is_eligible_child = person("is_fl_sr_child_eligible", period)
    return spm_unit.sum(where(is_eligible_child, daily_rate * attending_days, 0))


class fl_sr(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Florida School Readiness program benefit"
    definition_period = MONTH
    defined_for = "is_fl_sr_eligible"
    reference = (
        "https://flrules.org/gateway/RuleNo.asp?ID=6M-4.400",
        "https://www.flsenate.gov/laws/statutes/2025/1002.84",
        "https://www.flsenate.gov/Laws/Statutes/2025/1002.87",
        "https://flrules.org/gateway/RuleNo.asp?ID=6M-4.500",
        # Form DEL-SR 20, sections 44-45. PDF pages 12-13
        "https://flrules.org/gateway/readRefFile.asp?refId=15178&filename=Form%20DEL-SR%2020.pdf#page=12",
        # PDF pages 12-13
        "https://flrules.org/gateway/readRefFile.asp?refId=19027&filename=Form%20DEL-SR%2020_clean%206M-4.610.pdf#page=12",
    )

    def formula(spm_unit, period, parameters):
        # DEL-SR 20 pays the approved rate less the family copay (6M-4.400(4)-(5)).
        reimbursement = fl_sr_scheduled_reimbursement(spm_unit, period)
        copay = spm_unit("fl_sr_copay", period)
        return max_(reimbursement - copay, 0)

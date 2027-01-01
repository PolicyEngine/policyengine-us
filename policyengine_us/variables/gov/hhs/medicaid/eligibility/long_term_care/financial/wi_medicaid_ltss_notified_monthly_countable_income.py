from policyengine_us.model_api import *


class wi_medicaid_ltss_notified_monthly_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin Medicaid LTSS notified monthly countable income schedule"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly SSI-methodology countable income originally budgeted "
        "for this month when an earlier Wisconsin medically needy deductible "
        "notice was issued under Approved State Plan SPA WI-25-0005 p. 90 and "
        "WI MEH § 24.6.1. Supply this (>= 0) for months whose originally "
        "notified monthly income differed from the notice month's income (for "
        "example, a known future income change already factored into the "
        "initial notice), so later post-notice income increases remain "
        "disregarded while later decreases below the notified monthly schedule "
        "reduce the deductible. Defaults to -1 (falls back to notice-month "
        "countable income for post-notice months)."
    )
    reference = (
        "https://www.dhs.wisconsin.gov/mandatoryreports/mastateplan/macproforms.pdf#page=90",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/24/24.6.htm",
    )

    def formula(person, period, parameters):
        return -1

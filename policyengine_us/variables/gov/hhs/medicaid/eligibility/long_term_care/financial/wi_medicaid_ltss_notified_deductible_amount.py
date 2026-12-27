from policyengine_us.model_api import *


class wi_medicaid_ltss_notified_deductible_amount(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin Medicaid LTSS notified 6-month deductible amount"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional exact 6-month Wisconsin SSI-related medically needy "
        "deductible amount initially determined and notified to the member "
        "in this month of the deductible period under Approved State Plan "
        "SPA WI-25-0005 p. 90 and Wisconsin MEH § 24.6.1. Under MEH § 24.6.1, "
        "initial deductible creation must include all income changes known "
        "at creation, and once notified the deductible amount can never "
        "increase for post-notification income increases (while decreasing "
        "if recalculated downward after an income decrease). Supply this "
        "amount (>= 0) when an earlier notice incorporated known future "
        "income changes or differed from a flat-income projection, together "
        "with optional per-month wi_medicaid_ltss_notified_monthly_countable_income "
        "values for months whose originally notified monthly income differed "
        "from the notice month so later drops below that notified schedule "
        "reduce the deductible while post-notice increases remain disregarded; "
        "when omitted (-1), an earlier wi_medicaid_ltss_deductible_already_notified "
        "flag derives the notified cap from non-increasing monthly income "
        "from the notice month forward. A monthly formula resets this input "
        "to -1 in unspecified months."
    )
    reference = (
        "https://www.dhs.wisconsin.gov/mandatoryreports/mastateplan/macproforms.pdf#page=90",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/24/24.6.htm",
    )

    def formula(person, period, parameters):
        return -1

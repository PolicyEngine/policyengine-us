from policyengine_us.model_api import *


class medicaid_ltss_state_local_needs_based_assistance_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = (
        "Medicaid LTSS state/local needs-based assistance explicitly supplied in month"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set automatically for each month in which "
        "medicaid_ltss_state_local_needs_based_assistance is explicitly "
        "supplied so one-month spenddown states (LA, WV, MD) do not carry a "
        "prior calendar month's state/local assistance exclusion forward "
        "into subsequent months. A monthly formula resets this marker to "
        "False in unspecified months."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-K/section-416.1124"

    def formula(person, period, parameters):
        return False

from policyengine_us.model_api import *


class medicaid_ltss_ssdi_entitlement_ended(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant's SSDI entitlement ended before this month"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a person who received positive annual Title II SSDI "
        "benefits earlier in the calendar year is no longer entitled to SSDI "
        "during the current budget month, preventing expired annual SSDI "
        "amounts from establishing current-month Medicaid disability or "
        "certified disability allowances."
    )
    reference = "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-F/section-435.541"

    def formula(person, period, parameters):
        # Formula prevents a one-month input from carrying into later months.
        return False

from policyengine_us.model_api import *


class mo_tanf_months_since_two_thirds_disregard_with_grant(Variable):
    value_type = int
    entity = Person
    label = (
        "Months since last Missouri TANF grant with the two-thirds earnings disregard"
    )
    definition_period = MONTH
    defined_for = StateCode.MO
    documentation = (
        "For reinstatement, enter the number of months since the earner last "
        "received both a Temporary Assistance cash grant and the two-thirds "
        "disregard for their current employment. Use zero when there is no "
        "such prior month or its date is unknown. A grant in the previous "
        "month is one month ago."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/"
    )

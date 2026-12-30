from policyengine_us.model_api import *


class or_medicaid_child_certification_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Effective month of Oregon ordinary child Medicaid certification"
    documentation = (
        "Enter the month number in the year a confirmed MAGI child continuous "
        "eligibility period starts, with no outstanding information requests. "
        "Use the request month for an approved application or the month after "
        "the renewal due date for an approved renewal. Zero means unknown."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135"
    )

    def formula(person, period, parameters):
        return 0

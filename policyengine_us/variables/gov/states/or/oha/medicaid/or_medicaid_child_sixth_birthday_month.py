from policyengine_us.model_api import *


class or_medicaid_child_sixth_birthday_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Month an Oregon Medicaid child turns six"
    documentation = (
        "Enter the month number in the year the child turns six to include "
        "the birthday month in Oregon continuous eligibility. Zero means "
        "no reported sixth birthday this year."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135"
    )

    def formula(person, period, parameters):
        return 0

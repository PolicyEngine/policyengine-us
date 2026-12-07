from policyengine_us.model_api import *


class nd_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "North Dakota Medicaid LTSS dependent family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly dependent family member income allowance deducted in North "
        "Dakota institutional spousal-impoverishment recipient-liability "
        "budgeting (N.D. Admin. Code § 75-02-02.1-40(1)(b)(4)). Resets to 0 "
        "in unspecified months."
    )
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf"

    def formula(person, period, parameters):
        return 0

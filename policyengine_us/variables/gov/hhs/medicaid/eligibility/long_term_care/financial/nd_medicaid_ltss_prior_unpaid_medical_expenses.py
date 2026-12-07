from policyengine_us.model_api import *


class nd_medicaid_ltss_prior_unpaid_medical_expenses(Variable):
    value_type = float
    entity = Person
    label = "North Dakota Medicaid LTSS prior unpaid medical expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly verified prior unpaid medical expenses subtracted from North "
        "Dakota recipient liability up to the $15/month statutory cap under "
        "N.D. Admin. Code § 75-02-02.1-41.1(1). Resets to 0 in unspecified "
        "months."
    )
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf"

    def formula(person, period, parameters):
        return 0

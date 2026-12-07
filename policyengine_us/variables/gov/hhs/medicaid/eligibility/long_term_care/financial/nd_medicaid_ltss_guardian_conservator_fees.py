from policyengine_us.model_api import *


class nd_medicaid_ltss_guardian_conservator_fees(Variable):
    value_type = float
    entity = Person
    label = "North Dakota Medicaid LTSS guardian or conservator fees"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly court-approved guardian or conservator fees deducted in "
        "North Dakota institutional recipient-liability budgeting, capped at "
        "5% of countable gross monthly income under N.D. Admin. Code "
        "§ 75-02-02.1-38.1(3)(f). Resets to 0 in unspecified months."
    )
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf"

    def formula(person, period, parameters):
        return 0

from policyengine_us.model_api import *


class tx_mbi_pass_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In unearned income set aside under an approved Plan to Achieve Self-Support"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1124#c_13",
        "https://www.law.cornell.edu/cfr/text/20/416.1180",
    )

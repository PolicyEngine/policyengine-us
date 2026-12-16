from policyengine_us.model_api import *


class tx_mbi_disaster_premium_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Texas Medicaid Buy-In recipient has a federally declared disaster premium exemption for this month"
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-117"
    )

    def formula(person, period, parameters):
        # A verified exemption applies only to the reported coverage months.
        return False

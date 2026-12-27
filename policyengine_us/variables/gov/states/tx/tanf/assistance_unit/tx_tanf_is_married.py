from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._spouses import state_is_married


class tx_tanf_is_married(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Married, for Texas TANF's rules on parents under 18"
    documentation = (
        "Whether the marital unit is a couple, as other state rules read it. The "
        "monthly formulas share this answer, so a simulation works it out once a year."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403"
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        return state_is_married(person, period)

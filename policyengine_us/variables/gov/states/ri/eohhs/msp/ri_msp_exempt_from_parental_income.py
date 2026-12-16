from policyengine_us.model_api import *


class ri_msp_exempt_from_parental_income(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.RI
    label = "Rhode Island exemption from parental income deeming"
    reference = "https://rules.sos.ri.gov/regulations/part/210-40-05-1"
    documentation = """
    The child is legally emancipated, or is ineligible for SSI and
    participates in a state-administered foster care or adoption subsidy
    program. Report the Katie Beckett exception separately because it also
    applies to resources.
    """

    def formula(person, period, parameters):
        return False

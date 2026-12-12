from policyengine_us.model_api import *


class ri_msp_seeks_katie_beckett(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.RI
    label = "Seeking Rhode Island Medicaid LTSS through Katie Beckett"
    reference = "https://rules.sos.ri.gov/regulations/part/210-40-05-1"
    documentation = """
    The child is applying for long-term services and supports through the
    Katie Beckett option. Rhode Island excludes parental income and
    resources for these children.
    """

    def formula(person, period, parameters):
        return False

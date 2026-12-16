from policyengine_us.model_api import *


class ri_msp_in_qualifying_residential_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.RI
    label = "Rhode Island Community Medicaid couple in qualifying residential care"
    reference = "https://rules.sos.ri.gov/regulations/part/210-40-05-1"
    documentation = """
    Both spouses receive Community Medicaid and reside in a qualifying
    residential care setting serving at least four people. Report for either
    spouse for each applicable month. Section 1.11.2(A)(2)(b)(2) treats them
    as individuals even when they live together.
    """

    def formula(person, period, parameters):
        return False

from policyengine_us.model_api import *


class mn_ui_subsequent_covered_wages(Variable):
    """Wages paid for actual work in subsequent covered employment, in
    completed quarters that started after the prior account took effect.
    Used for a new account after the prior benefit year expires. PolicyEngine
    cannot derive these wages from annual data, so this is a direct input.
    """

    value_type = float
    entity = Person
    label = "Minnesota UI subsequent covered wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/268.07#stat.268.07.2"

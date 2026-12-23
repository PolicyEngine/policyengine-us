from policyengine_us.model_api import *


class va_ui_second_high_quarter_wages(Variable):
    """Insured wages paid in the second-highest quarter of the regular base period.

    This is a direct input because PolicyEngine cannot derive quarterly
    wages from annual data.
    """

    value_type = float
    entity = Person
    label = "Virginia UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
    )

from policyengine_us.model_api import *


class va_ui_base_period_wages(Variable):
    """Total insured wages paid in the regular Virginia UI base period.

    The regular base period is the first four of the last five completed
    calendar quarters before the benefit year. This is a direct input
    because PolicyEngine cannot derive base-period wages from annual data.
    """

    value_type = float
    entity = Person
    label = "Virginia UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-204/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-607/",
    )

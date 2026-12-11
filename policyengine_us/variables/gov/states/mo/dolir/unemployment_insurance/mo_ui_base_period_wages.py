from policyengine_us.model_api import *


class mo_ui_base_period_wages(Variable):
    """Total covered wages paid in the regular base period.

    The base period is the first four of the last five completed calendar
    quarters before the benefit year starts. This is a direct input that
    PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Missouri UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=288.030"

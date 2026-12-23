from policyengine_us.model_api import *


class mo_ui_second_high_quarter_wages(Variable):
    """Covered wages paid in the second-highest quarter of the regular base period.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Missouri UI second-highest quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=288.038"

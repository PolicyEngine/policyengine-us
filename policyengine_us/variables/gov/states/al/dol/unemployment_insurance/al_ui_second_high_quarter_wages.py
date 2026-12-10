from policyengine_us.model_api import *


class al_ui_second_high_quarter_wages(Variable):
    """Direct input: wages for insured work paid in the second-highest-wage quarter of the regular base period.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    Enter only the amount described here; the default of zero means unknown.
    """

    value_type = float
    entity = Person
    label = "Alabama UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL

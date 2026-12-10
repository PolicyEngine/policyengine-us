from policyengine_us.model_api import *


class al_ui_gross_weekly_earnings(Variable):
    """Direct input: wages payable for the claimed week.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    Enter only the amount described here; the default of zero means unknown.
    """

    value_type = float
    entity = Person
    label = "Alabama UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL

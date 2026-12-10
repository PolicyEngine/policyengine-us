from policyengine_us.model_api import *


class al_ui_base_period_wages(Variable):
    """Direct input: total wages for insured work paid in the first four of the last five completed calendar quarters.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    Enter only the amount described here; the default of zero means unknown.
    """

    value_type = float
    entity = Person
    label = "Alabama UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL

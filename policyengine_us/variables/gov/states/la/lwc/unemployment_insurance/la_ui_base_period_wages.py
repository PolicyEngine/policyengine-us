from policyengine_us.model_api import *


class la_ui_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Louisiana UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA

    """Direct claimant input that PolicyEngine cannot derive from annual data."""

from policyengine_us.model_api import *


class la_ui_quarters_with_wages(Variable):
    value_type = int
    entity = Person
    label = "Louisiana UI number of base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA

    """Direct claimant input that PolicyEngine cannot derive from annual data."""

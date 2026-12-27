from policyengine_us.model_api import *


class nm_ui_quarters_with_wages(Variable):
    """Direct claimant input that PolicyEngine cannot derive from annual data."""

    value_type = int
    entity = Person
    label = "New Mexico UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NM

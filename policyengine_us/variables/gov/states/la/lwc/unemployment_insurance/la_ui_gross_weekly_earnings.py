from policyengine_us.model_api import *


class la_ui_gross_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Louisiana UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA

    """Direct claimant input that PolicyEngine cannot derive from annual data."""

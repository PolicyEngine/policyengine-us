from policyengine_us.model_api import *


class ky_ui_high_quarter_wages(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868"

    # Direct input: PolicyEngine cannot derive this base-period figure from
    # annual income data.

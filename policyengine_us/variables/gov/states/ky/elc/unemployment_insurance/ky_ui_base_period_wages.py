from policyengine_us.model_api import *


class ky_ui_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32243"

    # Direct input: PolicyEngine cannot derive this base-period figure from
    # annual income data.

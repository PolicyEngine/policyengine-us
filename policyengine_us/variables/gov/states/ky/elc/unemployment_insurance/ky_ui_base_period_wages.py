from policyengine_us.model_api import *


class ky_ui_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243"

    # Direct input: PolicyEngine cannot derive this weekly/base-period figure
    # from annual income data. For weekly earnings, the value is assumed
    # constant across the claimed weeks.

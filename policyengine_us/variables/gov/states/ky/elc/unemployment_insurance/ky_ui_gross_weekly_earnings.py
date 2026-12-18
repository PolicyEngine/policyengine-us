from policyengine_us.model_api import *


class ky_ui_gross_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI gross weekly earnings during a partial unemployment week"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32298"

    # Direct input: PolicyEngine cannot derive this weekly/base-period figure
    # from annual income data. For weekly earnings, the value is assumed
    # constant across the claimed weeks.

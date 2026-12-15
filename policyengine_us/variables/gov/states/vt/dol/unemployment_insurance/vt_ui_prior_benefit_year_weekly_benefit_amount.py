from policyengine_us.model_api import *


class vt_ui_prior_benefit_year_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Vermont UI weekly benefit amount from the prior benefit year"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VT

    # Direct input: PolicyEngine cannot derive this claim-level figure from annual data.

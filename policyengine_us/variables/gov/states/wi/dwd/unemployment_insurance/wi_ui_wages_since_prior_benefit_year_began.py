from policyengine_us.model_api import *


class wi_ui_wages_since_prior_benefit_year_began(Variable):
    """Wages earned in covered work since the most recent paid benefit year began.

    Include work covered by any state's or federal UI law. This is a direct
    input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Wisconsin UI wages earned since the prior benefit year began"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WI
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/108/04/4/c"

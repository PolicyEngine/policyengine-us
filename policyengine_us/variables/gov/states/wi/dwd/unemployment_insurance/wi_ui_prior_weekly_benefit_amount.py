from policyengine_us.model_api import *


class wi_ui_prior_weekly_benefit_amount(Variable):
    """Latest payable weekly rate in the most recent benefit year with benefits paid.

    Leave at zero for claims with no such prior benefit year. This is a direct
    input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Wisconsin UI prior weekly benefit amount"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WI
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/108/04/4/c"

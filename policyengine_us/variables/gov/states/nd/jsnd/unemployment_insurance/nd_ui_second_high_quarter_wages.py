from policyengine_us.model_api import *


class nd_ui_second_high_quarter_wages(Variable):
    """Wages paid in the claimant's second-highest base-period quarter. PolicyEngine cannot derive this weekly or quarterly
    figure from annual data, so it is a direct input that defaults to zero.
    """

    value_type = float
    entity = Person
    label = "North Dakota UI second-highest-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = ("https://ndlegis.gov/cencode/t52c06.pdf#page=7",)

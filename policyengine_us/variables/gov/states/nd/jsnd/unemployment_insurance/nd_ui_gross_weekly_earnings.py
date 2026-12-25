from policyengine_us.model_api import *


class nd_ui_gross_weekly_earnings(Variable):
    """Wages payable for a week of partial unemployment. PolicyEngine cannot derive this weekly or quarterly
    figure from annual data, so it is a direct input that defaults to zero.
    """

    value_type = float
    entity = Person
    label = "North Dakota UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = ("https://ndlegis.gov/cencode/t52c06.pdf#page=9",)

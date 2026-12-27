from policyengine_us.model_api import *


class in_ui_last_two_quarters_wages(Variable):
    """Wage credits in the last two quarters of the standard base period.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Indiana UI last two base period quarters' wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",)

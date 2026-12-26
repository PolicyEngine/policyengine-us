from policyengine_us.model_api import *


class in_ui_gross_weekly_earnings(Variable):
    """Gross remuneration for work in a representative claimed week.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Indiana UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_5.pdf#page=1",)

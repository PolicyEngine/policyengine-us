from policyengine_us.model_api import *


class in_ui_base_period_wages(Variable):
    """Total wage credits in the standard base period, the first four of the
    last five completed calendar quarters before the benefit period begins.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Indiana UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_2.pdf#page=3",)

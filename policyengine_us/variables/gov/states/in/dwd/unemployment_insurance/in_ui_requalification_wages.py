from policyengine_us.model_api import *


class in_ui_requalification_wages(Variable):
    """Remuneration in employment after the preceding benefit year began.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Indiana UI wages for requalification"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",)

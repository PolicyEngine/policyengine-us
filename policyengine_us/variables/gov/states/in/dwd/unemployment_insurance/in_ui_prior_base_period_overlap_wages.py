from policyengine_us.model_api import *


class in_ui_prior_base_period_overlap_wages(Variable):
    """Current base-period wage credits earned on or before the last day of
    the prior base period. Enter zero when there is no prior base period or
    none of the current wage credits fall before that cutoff.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Indiana UI base period wages through the end of the prior base period"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",)

from policyengine_us.model_api import *


class in_ui_requalification_performed_insured_work(Variable):
    """Whether the claimant performed insured work after the preceding benefit
    year began.

    PolicyEngine cannot derive this figure from annual data. Supply it as
    a direct input, which defaults to zero.
    """

    value_type = bool
    entity = Person
    label = "Indiana UI performed insured work for requalification"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",)

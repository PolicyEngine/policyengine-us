from policyengine_us.model_api import *


class al_ui_second_high_quarter_wages(Variable):
    """Direct input: wages for insured work paid in the base-period quarter
    with the second-highest total wages (Ala. Code § 25-4-72(b)). When two
    quarters tie for the highest, enter the tied amount here as well. The
    same amount is also part of al_ui_base_period_wages.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    """

    value_type = float
    entity = Person
    label = "Alabama UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-72"

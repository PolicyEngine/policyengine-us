from policyengine_us.model_api import *


class al_ui_high_quarter_wages(Variable):
    """Direct input: wages for insured work paid in the base-period quarter
    in which total wages were the highest (Ala. Code §§ 25-4-72(b) and
    25-4-77(a)(6)). The same amount is also part of al_ui_base_period_wages.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    The default of zero means no weekly benefit amount.
    """

    value_type = float
    entity = Person
    label = "Alabama UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-72",
        "https://alaleg.gov/code-of-alabama?section=25-4-77",
    )

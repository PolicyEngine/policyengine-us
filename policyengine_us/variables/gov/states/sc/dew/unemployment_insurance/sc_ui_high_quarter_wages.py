from policyengine_us.model_api import *


class sc_ui_high_quarter_wages(Variable):
    """Insured-work wages paid in the highest-earning quarter of the standard
    base period (§§ 41-27-140, 41-27-150(A) and 41-27-310). PolicyEngine cannot
    derive quarterly wages from annual data, so this is a direct input.
    """

    value_type = float
    entity = Person
    label = "South Carolina UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SC
    reference = "https://www.scstatehouse.gov/code/t41c027.php"

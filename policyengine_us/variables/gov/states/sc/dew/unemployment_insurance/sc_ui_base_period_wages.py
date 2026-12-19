from policyengine_us.model_api import *


class sc_ui_base_period_wages(Variable):
    """Insured-work wages paid during the first four of the last five
    completed calendar quarters preceding the benefit year (§ 41-27-150(A)).
    PolicyEngine cannot derive base-period wages from annual data, so this
    is a direct input.
    """

    value_type = float
    entity = Person
    label = "South Carolina UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
    )

from policyengine_us.model_api import *


class mi_ui_high_quarter_wages(Variable):
    """Wages paid in the highest-wage calendar quarter of the base period.
    PolicyEngine cannot derive quarterly wages from annual data, so this
    is a direct input rather than a calculated value.
    """

    value_type = float
    entity = Person
    label = "Michigan UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-46",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
    )

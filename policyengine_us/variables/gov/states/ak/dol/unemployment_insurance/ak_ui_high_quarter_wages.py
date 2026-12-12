from policyengine_us.model_api import *


class ak_ui_high_quarter_wages(Variable):
    """Highest quarterly wages from the Alaska monetary determination.

    For an extension, use the highest amount after adding each extension
    quarter's wages to the corresponding quarter of incapacity under
    8 AAC 85.075(b)(5). PolicyEngine cannot derive this input from annual data.
    """

    value_type = float
    entity = Person
    label = "Alaska UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK

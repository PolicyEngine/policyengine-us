from policyengine_us.model_api import *


class id_ui_second_high_quarter_wages(Variable):
    """Wages in the second-highest quarter of the regular base period; retained as a standard UI input although Idaho does not use it.

    This is a direct input because PolicyEngine cannot derive it from annual
    household data. It defaults to zero and must be supplied by the user.
    """

    value_type = float
    entity = Person
    label = "Idaho UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

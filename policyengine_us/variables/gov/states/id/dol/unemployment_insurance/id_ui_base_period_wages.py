from policyengine_us.model_api import *


class id_ui_base_period_wages(Variable):
    """Total wages in the regular base period.

    This is a direct input because PolicyEngine cannot derive it from annual
    household data. It defaults to zero and must be supplied by the user.
    """

    value_type = float
    entity = Person
    label = "Idaho UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

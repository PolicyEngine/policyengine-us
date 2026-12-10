from policyengine_us.model_api import *


class id_ui_quarters_with_wages(Variable):
    """Number of regular-base-period quarters with wages; retained as a standard UI input although Idaho does not impose a quarters test.

    This is a direct input because PolicyEngine cannot derive it from annual
    household data. It defaults to zero and must be supplied by the user.
    """

    value_type = int
    entity = Person
    label = "Idaho UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

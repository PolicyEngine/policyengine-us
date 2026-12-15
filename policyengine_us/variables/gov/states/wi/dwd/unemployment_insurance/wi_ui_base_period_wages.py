from policyengine_us.model_api import *


class wi_ui_base_period_wages(Variable):
    """Covered wages credited to the first four of the last five completed quarters.

    Include qualifying federal service wages assigned to Wisconsin. This is a
    direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Wisconsin UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WI
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/108/04/4"

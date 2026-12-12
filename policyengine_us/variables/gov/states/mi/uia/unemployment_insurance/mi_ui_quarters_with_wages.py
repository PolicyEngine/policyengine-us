from policyengine_us.model_api import *


class mi_ui_quarters_with_wages(Variable):
    """Number of calendar quarters of the base period with wages paid.
    PolicyEngine cannot derive this count from annual data, so this is
    a direct input rather than a calculated value.
    """

    value_type = int
    entity = Person
    label = "Michigan UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MI
    reference = "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-46"

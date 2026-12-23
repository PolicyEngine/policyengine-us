from policyengine_us.model_api import *


class oh_ui_qualifying_weeks(Variable):
    """Number of calendar weeks in the base period with remuneration
    earned or paid in covered employment, as defined by ORC 4141.01(O)(1).
    PolicyEngine cannot derive this from annual data, so this is a direct
    input; populate through the household calculator or a test fixture.
    """

    value_type = int
    entity = Person
    label = "Ohio UI base period qualifying weeks"
    unit = "week"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.01"

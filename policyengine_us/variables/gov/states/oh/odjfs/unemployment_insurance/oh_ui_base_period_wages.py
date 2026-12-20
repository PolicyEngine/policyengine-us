from policyengine_us.model_api import *


class oh_ui_base_period_wages(Variable):
    """Covered remuneration for all qualifying weeks in the regular base
    period (the first four of the last five completed calendar quarters).
    PolicyEngine cannot derive this from annual data, so this is a direct
    input; populate through the household calculator or a test fixture.
    """

    value_type = float
    entity = Person
    label = "Ohio UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.01"

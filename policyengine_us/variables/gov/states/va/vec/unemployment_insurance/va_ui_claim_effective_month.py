from policyengine_us.model_api import *


class va_ui_claim_effective_month(Variable):
    """Month of the claim's effective date in the simulation year (1–12).

    This is a direct input because PolicyEngine cannot derive the claim
    effective date from annual data. Zero selects January's schedule.
    Supply the month of the effective Sunday for an ordinary claim.
    """

    value_type = int
    entity = Person
    label = "Virginia UI claim effective month"
    unit = "month"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
        "https://law.lis.virginia.gov/admincode/title16/agency5/chapter60/section10/",
    )

from policyengine_us.model_api import *


class va_ui_claim_effective_month(Variable):
    documentation = """
    Month of the claim's effective date (1-12). The model reads that month's
    weekly benefit table in the simulated year. Zero selects January's.

    Supply the month of the effective Sunday for an ordinary claim. A claim
    filed from July 1 to 4, 2026 takes effect on Sunday, June 28, so enter 6.

    For a claim that continues past January 1, keep the same month. A later
    year without its own value keeps the last one entered. The law keeps the
    claim on the table for its effective date (Va. Code § 60.2-602), and va_ui
    says which claims get the wrong table in the later year.

    This is a direct input because PolicyEngine cannot derive the claim
    effective date from annual data.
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

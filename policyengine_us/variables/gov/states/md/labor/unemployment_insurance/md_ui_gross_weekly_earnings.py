from policyengine_us.model_api import *


class md_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages payable for a week of partial unemployment, including
    any Maryland local election judge pay. Direct input that PolicyEngine
    cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Maryland UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-801.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=19",
    )

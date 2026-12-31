from policyengine_us.model_api import *


class az_ui_high_quarter_wages(Variable):
    documentation = """
    Insured wages paid in the highest-paid quarter of the regular base period.
    Use the same four quarters, and count the same work, as
    az_ui_base_period_wages describes.

    This is a direct input because PolicyEngine cannot derive quarterly wages
    from annual data.
    """

    value_type = float
    entity = Person
    label = "Arizona UI highest-quarter insured wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00771.htm",
        "https://www.azleg.gov/ars/23/00779.htm",
    )

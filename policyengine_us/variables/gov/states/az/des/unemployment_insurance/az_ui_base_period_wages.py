from policyengine_us.model_api import *


class az_ui_base_period_wages(Variable):
    documentation = """
    Total insured wages paid in the four quarters of the regular base period.

    This is a direct input because PolicyEngine cannot derive base-period wages
    from annual data.
    """

    value_type = float
    entity = Person
    label = "Arizona UI base-period insured wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00605.htm",
        "https://www.azleg.gov/ars/23/00771.htm",
        "https://www.azleg.gov/ars/23/00780.htm",
    )

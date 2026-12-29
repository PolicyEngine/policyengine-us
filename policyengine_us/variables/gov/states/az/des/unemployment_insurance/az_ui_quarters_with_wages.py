from policyengine_us.model_api import *


class az_ui_quarters_with_wages(Variable):
    documentation = """
    Number of regular base-period quarters with insured wages paid. Use
    the same four quarters, and count the same work, as az_ui_base_period_wages
    describes.

    This is a direct input because PolicyEngine cannot derive the number of
    quarters with wages from annual data.
    """

    value_type = int
    entity = Person
    label = "Arizona UI quarters with insured wages in the base period"
    unit = "quarter"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/23/00771.htm"

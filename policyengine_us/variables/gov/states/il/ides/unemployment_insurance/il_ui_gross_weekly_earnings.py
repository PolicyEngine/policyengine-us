from policyengine_us.model_api import *


class il_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages payable for a week claimed under Illinois UI.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Illinois UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K239.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K402.html",
    )

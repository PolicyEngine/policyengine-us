from policyengine_us.model_api import *


class co_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages earned during a week of unemployment. Despite the
    annual definition period, this holds a weekly amount assumed constant
    across the claim. PolicyEngine cannot derive weekly wages from annual
    data, so this is a direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Colorado UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CO
    reference = (
        # PDF pages 1325, 1333.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1325",
    )

from policyengine_us.model_api import *


class ca_ui_high_quarter_wages(Variable):
    """Covered wages in the highest-paid quarter of the standard base period
    under CUIC § 1281(a) and (d). PolicyEngine cannot derive quarterly wages
    from annual data, so this is a direct input. Defaults to zero.
    """

    value_type = float
    entity = Person
    label = "California UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CA
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
    )

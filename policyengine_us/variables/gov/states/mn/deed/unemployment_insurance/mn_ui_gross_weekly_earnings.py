from policyengine_us.model_api import *


class mn_ui_gross_weekly_earnings(Variable):
    """Gross deductible earnings in a representative claimed week, including
    holiday pay. Exclude earnings exempt under § 268.085, subd. 5(c) or (e).
    PolicyEngine cannot derive weekly earnings from annual data, so this is
    a direct input.
    """

    value_type = float
    entity = Person
    label = "Minnesota UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/268.085#stat.268.085.5"

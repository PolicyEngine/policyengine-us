from policyengine_us.model_api import *


class oh_ui_gross_weekly_earnings(Variable):
    """Remuneration payable with respect to a week of unemployment.
    PolicyEngine cannot derive weekly earnings from annual data, so this is
    a direct input representing earnings in each modeled claimed week.
    """

    value_type = float
    entity = Person
    label = "Ohio UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.30",
    )

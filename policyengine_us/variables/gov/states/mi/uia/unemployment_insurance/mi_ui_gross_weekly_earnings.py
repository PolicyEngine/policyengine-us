from policyengine_us.model_api import *


class mi_ui_gross_weekly_earnings(Variable):
    """Direct input: PolicyEngine cannot derive earnings in a claimed
    unemployment week from annual earnings data.
    """

    value_type = float
    entity = Person
    label = "Michigan unemployment insurance gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-48",
    )

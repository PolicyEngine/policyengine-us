from policyengine_us.model_api import *


class fl_tca_housing_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida TCA monthly housing subsidy"
    definition_period = MONTH
    default_value = -1
    unit = USD
    defined_for = StateCode.FL
    # DCF ESS Program Policy Manual 2420.0339 and 2420.0342, PDF pages 29-30
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=29"
    documentation = """
    Housing subsidy to deduct from gross rent when the group has no
    monthly tenant rent report. A negative value means no report for this month.
    """

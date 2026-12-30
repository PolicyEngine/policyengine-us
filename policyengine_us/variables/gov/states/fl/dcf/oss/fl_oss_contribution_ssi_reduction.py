from policyengine_us.model_api import *


class fl_oss_contribution_ssi_reduction(Variable):
    value_type = float
    entity = Person
    label = "SSI lost because of Florida OSS facility contributions"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2017/409.212",
        "https://www.flsenate.gov/Laws/Statutes/2026/409.212",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=41",
    )
    documentation = """
    Enter the SSI this resident lost this month due to an exempt facility
    contribution, including a denial or termination. Enter the actual SSI
    paid in ssi. The amount lost may differ from the amount contributed.
    Florida cannot increase OSS to replace the lost federal payment.
    """

    def formula(person, period, parameters):
        return 0

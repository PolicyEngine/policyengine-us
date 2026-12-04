from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_current_month_distributed_earnings(Variable):
    value_type = float
    entity = Person
    label = "Iowa MAIT current-month trust earnings paid out in the same month"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Current-month interest, dividends, or other trust earnings received "
        "by an Iowa Medical Assistance Income Trust (MAIT) and paid out to "
        "or for the beneficiary during the same month. Under Iowa Code "
        "§ 633C.1(12) and § 633C.3, current-month trust earnings count toward "
        "the beneficiary's total monthly income for the 125% statewide "
        "average private-pay nursing-facility charge MAIT ceiling when "
        "received by the trust, and are also countable income when paid out "
        "(distinct from distributions of prior principal reported in "
        "medicaid_ltss_qit_countable_distributions). Defaults to 0 each month."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/633C.1.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
    )

    def formula(person, period, parameters):
        return 0

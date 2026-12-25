from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_retained_trust_earnings(Variable):
    value_type = float
    entity = Person
    label = "Iowa MAIT monthly earnings retained by the trust"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly earnings or interest earned and retained inside an Iowa "
        "Medical Assistance Income Trust (MAIT) that are not otherwise "
        "included in the beneficiary's personal gross income. Under Iowa "
        "Code § 633C.1(12), 'total monthly income' for the strict 125% "
        "nursing-facility MAIT ceiling in § 633C.3(1)-(2) includes both "
        "income the beneficiary receives and income the trust earns and "
        "receives (even if retained in the trust rather than distributed). "
        "Defaults to 0."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/633C.1.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0

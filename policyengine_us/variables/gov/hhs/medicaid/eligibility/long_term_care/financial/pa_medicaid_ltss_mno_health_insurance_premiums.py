from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania Medicaid LTSS MNO health insurance premiums, deductibles, and coinsurance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly Medicare and other health insurance premiums, deductibles, "
        "and coinsurance deducted FIRST in Pennsylvania MNO-MA spenddown "
        "priority order under 55 Pa. Code § 181.14(e)(1) — ahead of "
        "non-covered and covered medical services (§ 181.14(e)(4)-(6), "
        "entered in medicaid_ltss_medically_needy_expenses) and projected "
        "institutional care (§ 181.14(e)(7)). Month-scoped (resets to 0 in "
        "other months)."
    )
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html"

    def formula(person, period, parameters):
        return 0

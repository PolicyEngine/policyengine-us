from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_noncovered_medical_expenses(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "PA Medicaid LTSS MNO non-covered medical service expenses"
    documentation = (
        "Monthly incurred unpaid non-covered medical or remedial services "
        "recognized under State law but not covered under the Pennsylvania "
        "State Plan, deducted in Pennsylvania MNO-MA spend-down priority "
        "order under 55 Pa. Code § 181.14(e)(4) — after health insurance "
        "premiums (§ 181.14(e)(1)) and ahead of State Plan covered medical "
        "services (§ 181.14(e)(5)-(6), medicaid_ltss_medically_needy_expenses) "
        "and projected institutional care (§ 181.14(e)(7)). Month-scoped "
        "(resets to 0 in unspecified months so prior-month bills do not "
        "carry forward)."
    )
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html"
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)

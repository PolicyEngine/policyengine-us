from policyengine_us.model_api import *


class co_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Colorado Medicaid LTSS modeled income exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Excludes monthly long-term care insurance benefit receipts from "
        "Colorado Medicaid LTSS eligibility income under 10 CCR 2505-10 "
        "§ 8.100.7.C.3, capped at unearned income remaining after valid "
        "income trust deposits. Long-term care insurance payments are "
        "applied toward patient payment post-eligibility rather than "
        "counted against the 300% special income limit."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        ltci = max_(person("medicaid_ltss_long_term_care_insurance_income", period), 0)
        remaining = max_(
            person("medicaid_ltss_qit_adjusted_unearned_income", period), 0
        )
        return where(
            state == state.possible_values.CO,
            min_(ltci, remaining),
            0,
        )

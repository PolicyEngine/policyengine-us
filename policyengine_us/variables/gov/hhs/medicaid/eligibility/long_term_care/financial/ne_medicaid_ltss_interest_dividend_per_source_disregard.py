from policyengine_us.model_api import *


class ne_medicaid_ltss_interest_dividend_per_source_disregard(Variable):
    value_type = float
    entity = Person
    label = "Nebraska Medicaid LTSS per-source interest and dividend disregard"
    documentation = (
        "Optional monthly total of Nebraska's $10/month per-source disregard "
        "across individual countable interest and dividend sources under "
        "477 Neb. Admin. Code ch. 22 §§ 005.02(F) and 005.02(M) (sum over "
        "each countable interest or dividend source of min(source_amount, $10)). "
        "When 0 (default), the screen automatically applies up to $10 for "
        "countable interest and up to $10 for countable dividends."
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    reference = (
        "https://www.law.cornell.edu/regulations/nebraska/"
        "477-Neb-Admin-Code-ch-22-SS-005"
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)

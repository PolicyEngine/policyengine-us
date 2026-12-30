from policyengine_us.model_api import *


class ms_wd_unearned_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi Working Disabled unearned income eligible"
    definition_period = MONTH
    reference = "https://medicaid.ms.gov/wp-content/uploads/2025/07/Chapter-400-ABD-and-MAGI-Eligibility-Criteria-and-Budgeting.-Revised-July-2025v2.pdf#page=32"
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dom.wd.eligibility.income
        countable = person("ms_wd_countable_unearned_income", period)
        return np.round(countable.astype(np.float64), 2) <= np.round(
            person("ms_wd_fpg", period).astype(np.float64) * p.limit.unearned, 2
        )

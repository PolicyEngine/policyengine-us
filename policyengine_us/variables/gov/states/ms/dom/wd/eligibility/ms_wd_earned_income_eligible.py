from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ms.dom.wd.income._ms_wd_marital_income import (
    ms_wd_annual_fpg,
    ms_wd_marital_income,
)


class ms_wd_earned_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi Working Disabled earned income eligible"
    definition_period = MONTH
    reference = "https://medicaid.ms.gov/wp-content/uploads/2025/07/Chapter-400-ABD-and-MAGI-Eligibility-Criteria-and-Budgeting.-Revised-July-2025v2.pdf#page=32"
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dom.wd.eligibility.income
        limit = ms_wd_annual_fpg(person, period, parameters) * p.limit.earned
        # Compare cents before the one-half disregard. One extra cent of
        # yearly wages would otherwise round away as half a countable cent.
        share = 1 - p.exclusions.earned.remainder_disregard
        if has_input_for_period(
            person.simulation, "ms_wd_countable_earned_income", period
        ):
            countable = person("ms_wd_countable_earned_income", period)
            remainder = countable.astype(np.float64) / share
        else:
            unearned, earned = ms_wd_marital_income(person, period, p.sources)
            general = max_(p.exclusions.general - max_(unearned, 0), 0)
            remainder = max_(earned - general - p.exclusions.earned.amount, 0)
        return np.rint(remainder * MONTHS_IN_YEAR * 100) <= np.rint(limit / share * 100)

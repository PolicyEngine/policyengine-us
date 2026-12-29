from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_countable_child_support import (
    support_decisions,
)
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_countable_gross_unearned_income import (
    annual_entry,
    other_unearned_income,
)
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_current_child_support_received import (
    cents,
)


class co_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Colorado TANF income eligible"
    definition_period = YEAR
    defined_for = StateCode.CO

    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=52"

    def formula(spm_unit, period, parameters):
        months, _ = eligible_months(spm_unit, period, parameters)
        return months > 0


def eligible_months(spm_unit, period, parameters):
    """Return payable months and the decisions for pre-exclusion deductions."""
    total = "co_tanf_countable_gross_unearned_income"
    support = "co_tanf_countable_child_support"
    equality = parameters(
        period
    ).gov.states.co.cdhs.tanf.need_standard.allow_equality_without_earnings
    opening, final, elapsed, final_equality, renewal = support_decisions(
        spm_unit, period, parameters
    )
    earlier, before, earlier_equality = renewal
    supplied, amount = annual_entry(spm_unit, total, period)
    entered, override = annual_entry(spm_unit, support, period)
    other = other_unearned_income(spm_unit, period, parameters)
    earned = cents(spm_unit("co_tanf_countable_earned_income_need", period))
    need = cents(spm_unit("co_tanf_need_standard", period))
    gross = spm_unit("co_tanf_countable_gross_earned_income", period)
    # Section 3.606.1.J.4 remains strict even for fully disregarded wages.
    no_earnings = (gross <= 0) & (earned <= 0)

    def passes(decision, allow_equality):
        unearned = where(supplied, amount, other + where(entered, override, decision))
        income = np.round(earned + unearned, 2)
        return (income < need) | ((income == need) & no_earnings & allow_equality)

    first = passes(opening, equality)
    middle = passes(earlier, earlier_equality)
    last = passes(final, final_equality)
    months = (
        first * before + middle * (elapsed - before) + last * (MONTHS_IN_YEAR - elapsed)
    )
    return months, (first, before, middle)

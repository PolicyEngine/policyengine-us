from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    paid_premiums,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_countable_earned_income import (
    earned_by_person,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_countable_unearned_income import (
    unearned_by_person,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_unsettled_child_support import (
    support_counts,
)


class nd_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_20.htm"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        total = add(
            spm_unit,
            period,
            ["nd_tanf_countable_earned_income", "nd_tanf_countable_unearned_income"],
        )
        person = spm_unit.members
        parent = person("nd_tanf_is_minor_caretakers_parent", period)
        if not np.any(parent):
            return total
        support = person("nd_tanf_child_support_received", period)
        excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
        counted_support = max_(max_(support, 0) - excluded, 0)
        unearned = person("nd_tanf_gross_unearned_income", period) - support
        # The income of the minor caretaker and the baby, as in the two sums.
        in_grant = counted_support if support_counts(period) else 0
        own = earned_by_person(person, period) + unearned_by_person(
            person, period, unearned + in_grant, False
        )
        # N.D.A.C. 75-02-01.2-31(2): what is left of the parents' income.
        p = parameters(period).gov.states.nd.dhs.tanf
        expense = p.income.deductions.standard_employment_expense
        wages = person("tanf_gross_earned_income", period)
        earned = max_(wages - max_(wages * expense.rate, expense.minimum), 0)
        paid = add(person, period, ["child_support_expense", "alimony_expense"])
        paid = max_(paid, 0) + paid_premiums(person, period)
        income = earned + unearned + counted_support - paid
        needy = person("is_person_demographic_tanf_eligible", period) & person(
            "nd_tanf_meets_deprivation_requirement", period
        )
        dependent = person("is_tax_unit_dependent", period.this_year)
        others = spm_unit.sum(dependent & ~needy)
        others = min_(others, p.benefit.max_children).astype(int)
        needs = p.benefit.standard_of_need[np.full_like(others, 2)][others]
        left = max_(spm_unit.sum(parent * income) - needs, 0)
        with_own_case = spm_unit.sum(where(parent, 0, own)) + left
        return where(spm_unit.any(parent), with_own_case, total)

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    identified_parent,
)


class co_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program countable income"
    documentation = (
        "From 2026, the earnings of a person under 18 are left out if an adult "
        "is in the family unit. If that person is a parent, enter "
        "own_children_in_household for them, name them in the child's "
        "parent_1_id or parent_2_id, or set is_parent to true. Otherwise the "
        "model takes them for the child's brother or sister."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=22",
        # PDF pages 54-55
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=54",
    )
    unit = USD

    def formula_2015(spm_unit, period, parameters):
        ccap = parameters(period).gov.states.co.ccap
        p = ccap.income.countable_income
        income = add(spm_unit, period, p.sources)
        # 8 CCR 1403-1-3.111(J)(1) excludes a child's earnings unless the child
        # is a teen parent. The edition effective March 17, 2025 has this rule.
        # The model applies it from January 2026 on.
        if period.start.year >= 2026:
            person = spm_unit.members
            child = each_age_in_month(person, period) < 18
            # Without an adult, the working teen may be the only caretaker
            # even when nobody supplied a parent link.
            adult_present = spm_unit.project(spm_unit.any(~child))
            exclude = (
                child & adult_present & ~identified_parent(person, period.this_year)
            )
            earnings = add(person, period, ccap.activity.earned_income_sources)
            earnings = earnings + person("co_ccap_partnership_income", period)
            income = income - spm_unit.sum(where(exclude, earnings, 0))
        paid = spm_unit.members("co_ccap_qualifying_child_support_paid", period)
        deduction = spm_unit.sum(max_(paid, 0))
        return income - p.deduct_qualifying_child_support * deduction

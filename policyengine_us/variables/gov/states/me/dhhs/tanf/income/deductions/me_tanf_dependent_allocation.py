from policyengine_us.model_api import *


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation"
    documentation = "Income that adults in the assistance unit keep for a spouse or child who is left out of the unit because of SSI."
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. IV, Section B(4)(a)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=4"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        person = spm_unit.members
        member = person("me_tanf_is_assistance_unit_member", period)
        child = person("me_tanf_is_dependent_child", period)

        # The rule covers people whom an adult in the unit must support by
        # law. The model takes these to be a spouse and children in the
        # adult's tax unit. The rule also skips people with assets above
        # Maine's limit. SSI's own limit is lower, so nobody here is.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        payer = member & ~child & head_or_spouse
        supported = ~member & (child | head_or_spouse) & person.tax_unit.any(payer)

        # The rule deducts "the appropriate full need standard". Use the
        # child-only chart for children and the regular chart with a spouse.
        size = clip(spm_unit.sum(supported).astype(int), 1, p.max_unit_size)
        need = p.standard_of_need.amount[size]
        if p.child_only_chart_available:
            need = where(
                spm_unit.any(supported & ~child),
                need,
                p.standard_of_need.child_only_amount[size],
            )

        # Only the adults' own income can be allocated. Child support is the
        # child's income (Section D(7)).
        earned = person("me_tanf_earned_income_after_disregard_person", period)
        unearned = person("me_tanf_gross_unearned_income", period) - person(
            "child_support_received", period
        )
        child_care = spm_unit("me_tanf_child_care_deduction", period)
        income = max_(spm_unit.sum(earned * payer) - child_care, 0) + spm_unit.sum(
            unearned * payer
        )
        return where(spm_unit.any(supported), min_(need, max_(income, 0)), 0)

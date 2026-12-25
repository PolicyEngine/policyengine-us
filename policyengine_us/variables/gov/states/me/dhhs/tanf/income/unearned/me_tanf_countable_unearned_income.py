from policyengine_us.model_api import *


class me_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-331",
        # 10-144 C.M.R. Ch. 331, Ch. IV, Sections D(7) and E(4), PDF pages 7, 9
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=7",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # Per 22 M.R.S. Section 3762: First $50/month of child support
        # is excluded from income calculations
        p = parameters(period).gov.states.me.dhhs.tanf
        person = spm_unit.members
        member = person("me_tanf_is_assistance_unit_member", period)
        child_support = person("child_support_received", period)

        # me_tanf_dependent_allocation takes income off the same per-person
        # amounts. Child support belongs to the child, so support paid to an
        # adult outside the unit still counts. A student who is a tax unit's
        # head or spouse can be a dependent child too. If a child in the unit is
        # in that tax unit, the support is taken to be that child's.
        unearned = add(spm_unit, period, ["me_tanf_unearned_income_person"])
        child = person("me_tanf_is_dependent_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        has_child = person.tax_unit.any(member & child & ~head_or_spouse)
        own_support = ~member & child & ~(head_or_spouse & has_child)
        counted_child_support = spm_unit.sum(child_support * ~own_support)
        child_support_deduction = min_(counted_child_support, p.child_support_deduction)

        return max_(unearned + counted_child_support - child_support_deduction, 0)

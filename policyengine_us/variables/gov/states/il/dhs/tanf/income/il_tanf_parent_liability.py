from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_disability_excluded_parent import (
    il_tanf_possible_parent,
    il_tanf_whole_dollar_levels,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.earned.il_tanf_countable_gross_earned_income import (
    il_tanf_budgeted_earnings,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.unearned.il_tanf_gross_unearned_income import (
    il_tanf_hidden_disability,
)


class il_tanf_parent_liability(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois TANF parent liability of parents outside the case"
    documentation = (
        "Parents outside the case because of SSI or disability payments above "
        "the payment level difference contribute only their remaining income "
        "after the parent liability deductions. Social Security and railroad "
        "disability payments qualify only through social_security_disability "
        "and railroad_disability_benefits, respectively. No input identifies "
        "a 100% veterans disability rating or Black Lung benefits."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15888",  # PM 10-04-04
        "https://www.dhs.state.il.us/page.aspx?item=15889",  # WAG 10-04-04
    )
    defined_for = StateCode.IL

    def formula_2018_10(spm_unit, period, parameters):
        person = spm_unit.members
        tanf = parameters(period).gov.states.il.dhs.tanf
        # A caretaker who isn't a parent has no liability for the children.
        outside = person("il_tanf_disability_excluded_parent", period)
        outside = outside & il_tanf_possible_parent(person, period)
        parents = spm_unit.sum(outside)
        # Step 1 excludes the spouse and children receiving TANF.
        size = max_(parents, 1)
        level, _ = il_tanf_whole_dollar_levels(spm_unit, period, parameters, size)
        # Step 2 allows one employment deduction and an SSI level per parent.
        p = tanf.income.initial_employment_deduction
        fpg = il_tanf_monthly_fpg(spm_unit, period, parameters, size, update_month=3)
        published = p.amount.calc(size)
        deduction = where(published > 0, published, max_(p.rate * fpg - level, 0))
        wages = spm_unit.sum(outside * il_tanf_budgeted_earnings(person, period))
        # Another person's entry of a Social Security total can hide the payment
        # that takes a parent out of the case. The parent still owes from it.
        hidden = il_tanf_hidden_disability(person, period.this_year) / MONTHS_IN_YEAR
        hidden = hidden * ~person("il_tanf_case_unknown", period)
        unearned = spm_unit.sum(
            outside * (person("il_tanf_gross_unearned_income", period) + hidden)
        )
        ssi_level = parameters(period).gov.ssa.ssi.amount.individual
        income = max_(wages - deduction, 0) + unearned - parents * ssi_level
        # Steps 3 and 4 deduct the payment level allowance and support paid.
        support = spm_unit.sum(
            outside
            * (
                person("child_support_expense", period)
                + person("alimony_expense", period)
            )
        )
        allowance = tanf.income.parent_liability_multiple * level
        return where(parents > 0, max_(income - allowance - support, 0), 0)

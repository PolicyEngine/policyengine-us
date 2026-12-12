from policyengine_us.model_api import *


class pell_grant_head_employment_expense_allowance(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head employment expense allowance"
    documentation = (
        "Employment expense allowance under the Student Aid Index formula: "
        "the lesser of 35 percent of the combined earned income of the head "
        "and spouse and a capped amount (Formula A line 7 and Formula C line "
        "7). Under Formula B it applies only to married students."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#c_4",
        "https://www.law.cornell.edu/uscode/text/20/1087pp#b",
        "https://www.law.cornell.edu/uscode/text/20/1087qq#b",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=12",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ed.pell_grant.sai.allowances.employment_expense
        earnings = max_(0, person.tax_unit("tax_unit_earned_income", period))
        allowance = min_(earnings * p.rate, p.cap)
        formula = person("pell_grant_formula", period)
        married = person.tax_unit("tax_unit_married", period)
        unmarried_formula_b = (formula == formula.possible_values.B) & ~married
        return where(unmarried_formula_b, 0, allowance)

from policyengine_us.model_api import *


class pell_grant_head_income_protection_allowance(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head income protection allowance"
    documentation = (
        "Income protection allowance against the total income of a dependent "
        "student's parents (Formula A, Table A2, by family size), of an "
        "independent student without dependents (Formula B, by marital "
        "status), or of an independent student with dependents (Formula C, "
        "Tables C2 and C3, by marital status and family size). Family size is "
        "the tax unit size."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#c_3",
        "https://www.law.cornell.edu/uscode/text/20/1087pp#b",
        "https://www.law.cornell.edu/uscode/text/20/1087qq#b",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=14",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ed.pell_grant.sai.allowances.ipa
        size = person.tax_unit("tax_unit_size", period)
        married = person.tax_unit("tax_unit_married", period)
        formula = person("pell_grant_formula", period)

        parents = p.parents
        extra_parents = max_(0, size - parents.max_family_size)
        formula_a = (
            parents.amount.calc(min_(size, parents.max_family_size))
            + extra_parents * parents.additional_person
        )

        without_dependents = p.independent_without_dependents
        formula_b = where(
            married, without_dependents.married, without_dependents.unmarried
        )

        with_dependents = p.independent_with_dependents
        capped_size = min_(size, with_dependents.max_family_size)
        extra = max_(0, size - with_dependents.max_family_size)
        married_amount = (
            with_dependents.married.amount.calc(capped_size)
            + extra * with_dependents.married.additional_person
        )
        unmarried_amount = (
            with_dependents.unmarried.amount.calc(capped_size)
            + extra * with_dependents.unmarried.additional_person
        )
        formula_c = where(married, married_amount, unmarried_amount)

        return select(
            [
                formula == formula.possible_values.A,
                formula == formula.possible_values.B,
            ],
            [formula_a, formula_b],
            default=formula_c,
        )

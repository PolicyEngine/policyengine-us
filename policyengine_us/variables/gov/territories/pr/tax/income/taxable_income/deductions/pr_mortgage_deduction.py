from policyengine_us.model_api import *


class pr_mortgage_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Puerto Rico home mortgage deduction"
    unit = USD
    documentation = (
        "Home mortgage interest up to $35,000 and the greater of 30% of this "
        "year's adjusted gross income plus exempt income, or the highest such "
        "limit of the three preceding years. Neither limit applies when the "
        "filer or spouse is 65 or older, on a joint or a separate return. "
        "Interest is the federally deductible "
        "amount. The separate rule for nonresident citizens is not modeled."
    )
    definition_period = YEAR
    reference = (
        # (1)(C)
        "https://law.justia.com/codes/puerto-rico/title-thirteen/subtitle-17/part-ii/chapter-1005/subchapter-c/30135/",
        "https://hacienda.pr.gov/sites/default/files/inst_individuals_2023.pdf#page=23",
    )
    defined_for = StateCode.PR

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.territories.pr.tax.income.taxable_income.deductions.mortgage

        # Line (i): 30% of adjusted gross income plus "any other income
        # excluded or exempt from the adjusted gross income".
        income = add(tax_unit, period, ["pr_agi", "pr_exempt_income"])
        current_year_limit = income * p.floor
        # Line (ii): the same limit "for any of the preceding three (3)
        # taxable years".
        prior_year_limit = tax_unit("pr_mortgage_deduction_prior_year_limit", period)
        limit = min_(max_(current_year_limit, prior_year_limit), p.max)

        mortgage_interest = add(tax_unit, period, ["deductible_mortgage_interest"])

        # "These limitations will not apply when the taxpayer or his/her
        # spouse is age 65 or older at the end of the taxable year."
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        meets_age = person("age", period) >= p.age_threshold
        # The rule does not ask for a joint return. Spouses filing separately
        # each head their own tax unit, as in pr_low_income_credit_eligible.
        head = person("is_tax_unit_head", period)
        marital_unit = person.marital_unit
        spouse_in_other_unit = (
            head & (marital_unit.nb_persons() == 2) & (marital_unit.sum(head) == 2)
        )
        other_spouse_meets_age = spouse_in_other_unit & marital_unit.any(
            head & meets_age
        )
        no_limit = tax_unit.any((head_or_spouse & meets_age) | other_spouse_meets_age)
        return where(no_limit, mortgage_interest, min_(mortgage_interest, limit))

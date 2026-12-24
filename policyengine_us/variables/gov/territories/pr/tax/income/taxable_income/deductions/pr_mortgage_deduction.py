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
        "filer or spouse is 65 or older. Interest is the federally deductible "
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
        no_limit = tax_unit.any(
            head_or_spouse & (person("age", period) >= p.age_threshold)
        )
        return where(no_limit, mortgage_interest, min_(mortgage_interest, limit))

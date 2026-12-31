from policyengine_us.model_api import *


class ga_retirement_income_exclusion_retirement_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia retirement income for the retirement income exclusion"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.georgia.gov/document/booklet/2021-it-511-individual-income-tax-booklet/download",  # Page 15
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download",  # Page 15
        "https://dor.georgia.gov/document/document/2024-it-511-individual-income-tax-booklet/download",  # Schedule 1, Page 2
        "https://advance.lexis.com/documentpage/?pdmfid=1000516&crid=fb5db531-a80f-4790-bddb-eefc8327ef60&config=00JAA1MDBlYzczZi1lYjFlLTQxMTgtYWE3OS02YTgyOGM2NWJlMDYKAFBvZENhdGFsb2feed0oM9qoQOMCSJFX5qkd&pddocfullpath=%2Fshared%2Fdocument%2Fstatutes-legislation%2Furn%3AcontentItem%3A65D2-CDH3-CGX8-044N-00008-00&pdcontentcomponentid=234186&pdteaserkey=sr1&pditab=allpods&ecomp=8s65kkk&earg=sr1&prid=66f02b0a-c5ae-4162-9535-127751546807",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.agi.exclusions.retirement
        # Georgia Schedule 1 Page 2 floors the earned-income portion and the
        # remaining retirement-income sources separately before adding them.
        countable_earned_income = max_(
            0, person("ga_retirement_exclusion_countable_earned_income", period)
        )
        # Ga. Comp. R. & Regs. r. 560-7-4-.02(3): Only retirement income included
        # in Georgia taxable income can be included. Subtract the military
        # retirement exclusion already taken under O.C.G.A. § 48-7-27(a)(5)(E).
        military_pay = person("military_retirement_pay", period)
        military_exclusion = person("ga_military_retirement_exclusion_person", period)
        remaining_military_pay = max_(0, military_pay - military_exclusion)
        # Schedule 1 subtracts U.S. obligations separately. Allocate only
        # unassigned interest, proportionally to each filer's unused capacity.
        unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        interest = filer * max_(0, person("taxable_interest_income", period))
        assigned = filer * max_(0, person("us_govt_interest_person", period))
        unassigned = max_(0, unit("us_govt_interest", period) - unit.sum(assigned))
        capacity = max_(0, interest - assigned)
        total = unit.sum(capacity)
        fraction = np.divide(
            min_(unassigned, total), total, out=np.zeros_like(total), where=total > 0
        )
        bonds = min_(interest, assigned) + capacity * fraction
        # Section 135 interest already excluded federally is outside the overlap.
        exclusions = above_the_line(parameters, period, ["us_bonds_for_higher_ed"])
        education = max_(0, add(person, period, exclusions))
        remaining = max_(0, bonds - education)
        # A dependent may report education expenses on the filers' return.
        unmatched = unit.sum(max_(0, education - bonds))
        balance = unit.sum(remaining)
        taxable_bonds = remaining * np.divide(
            max_(0, balance - unmatched),
            balance,
            out=np.zeros_like(balance),
            where=balance > 0,
        )
        other_retirement_income = (
            add(person, period, p.sources)
            + remaining_military_pay
            + person("ga_retirement_exclusion_line_13_s_corp_income", period)
            - taxable_bonds
        )
        countable_other_retirement_income = max_(0, other_retirement_income)
        return countable_earned_income + countable_other_retirement_income

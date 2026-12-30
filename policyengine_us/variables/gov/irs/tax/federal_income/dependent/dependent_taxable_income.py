from policyengine_us.model_api import *


class dependent_taxable_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent's federal taxable income"
    unit = USD
    documentation = (
        "Taxable income on a tax unit dependent's own federal income tax "
        "return: dependent_adjusted_gross_income less "
        "dependent_standard_deduction, floored at zero. From 2027, a sole "
        "filer also deducts eligible cash gifts that earned no credit, "
        "subject to the section 170(p) limits."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s63/#b",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
    )

    def formula(person, period, parameters):
        agi = person("dependent_adjusted_gross_income", period)
        standard_deduction = person("dependent_standard_deduction", period)
        return max_(0, agi - standard_deduction)

    def formula_2027_01_01(person, period, parameters):
        agi = person("dependent_adjusted_gross_income", period)
        standard_deduction = person("dependent_standard_deduction", period)
        # Section 170(p): the lone filer's cash gifts without the part that
        # earned the scholarship credit, as for other filers.
        p = parameters(period).gov.irs.deductions.itemized.charity
        cap = p.non_itemizers_amount[person.tax_unit("filing_status", period)]
        cash = person("federal_scholarship_charitable_cash_donations", period)
        gift = min_(min_(cap, cash), p.ceiling.all * max_(agi, 0))
        sole_filer = person.tax_unit.nb_persons() == 1
        return max_(0, agi - standard_deduction - where(sole_filer, gift, 0))

from policyengine_us.model_api import *


class ga_withheld_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Georgia withheld income tax"
    defined_for = StateCode.GA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=9",
        "https://www.legis.ga.gov/api/legislation/document/20252026/249080#page=2",
    )

    def formula(person, period, parameters):
        agi = person("adjusted_gross_income_person", period)
        p = parameters(period).gov.states.ga.tax.income
        # We apply the base standard deduction amount
        personal_exemptions = p.deductions.standard.amount["SINGLE"]
        reduced_agi = max_(agi - personal_exemptions, 0)
        # From 2024, O.C.G.A. 48-7-20(a.1) taxes all taxable income at a flat
        # rate, as in ga_income_tax_before_non_refundable_credits.
        if p.main.flat_applies:
            return p.main.flat_rate * reduced_agi
        return p.main.single.calc(reduced_agi)

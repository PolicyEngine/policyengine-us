from policyengine_us.model_api import *


class or_metro_shs_tax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Metro Supportive Housing Services personal income tax"
    defined_for = "in_metro_district_or"
    reference = (
        "https://www.portland.gov/revenue/personal-tax",
        # Metro Rule 7.06-1095, Taxable Income of a Resident. PDF page 342
        "https://www.oregonmetro.gov/sites/default/files/2026-12/metro-administrative-rules-complete-20261209.pdf#page=342",
    )

    def formula_2021(tax_unit, period, parameters):
        p = parameters(period).gov.local["or"].metro.tax.income.shs
        # Metro Rule 7.06-1095 uses Oregon taxable income for residents.
        taxable_income = tax_unit("or_taxable_income", period)
        filing_status = tax_unit("filing_status", period)
        return p.rate * max_(taxable_income - p.threshold[filing_status], 0)

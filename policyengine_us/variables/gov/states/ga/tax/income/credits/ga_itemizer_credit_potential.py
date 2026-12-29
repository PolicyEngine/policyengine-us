from policyengine_us.model_api import *


class ga_itemizer_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia itemizer tax credit"
    unit = USD
    definition_period = YEAR
    # O.C.G.A. § 48-7-27.1, SB 56 (2023) Section 2-5
    reference = (
        "https://www.legis.ga.gov/api/legislation/document/20232024/220219#page=10"
    )
    defined_for = StateCode.GA

    def formula(tax_unit, period, parameters):
        # Full-year and part-year residents who itemize their deductions
        # are entitled to a credit up to $300 per taxpayer
        itemizes = tax_unit("tax_unit_itemizes", period)
        taxpayer_count = tax_unit("head_spouse_count", period)
        p = parameters(period).gov.states.ga.tax.income.credits.itemizer
        return where(itemizes, p.amount * taxpayer_count, 0)

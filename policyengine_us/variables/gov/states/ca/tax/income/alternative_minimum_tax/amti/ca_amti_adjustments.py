from policyengine_us.model_api import *


class ca_amti_adjustments(Variable):
    value_type = float
    entity = TaxUnit
    label = "California AMTI adjustment"
    defined_for = StateCode.CA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ftb.ca.gov/forms/2022/2022-540-p.pdf",
        "https://www.ftb.ca.gov/forms/2025/2025-540-p-instructions.html",
    )

    def formula(tax_unit, period, parameters):
        # Line 1 -14
        p = parameters(period).gov.states.ca.tax.income.amt
        itemizes = tax_unit("ca_itemizes", period)
        standard_ded = tax_unit("ca_standard_deduction", period)
        itemized_sources = add(tax_unit, period, p.amti.sources)
        # Line 1 for the standard deduction or lines 2–5 for itemized adjustments.
        deductions = where(itemizes, itemized_sources, standard_ded)
        # Line 7: standard filers enter an adjustment only for interest
        # reported on federal Schedule E.
        investment_adjustment = where(
            itemizes,
            tax_unit("ca_investment_interest_deduction", period),
            tax_unit("ca_schedule_e_investment_interest_adjustment", period),
        )
        # Line 14
        return investment_adjustment + deductions

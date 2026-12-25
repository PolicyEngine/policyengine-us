from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Pennsylvania Property Tax/Rent Rebate"
    definition_period = YEAR
    reference = "https://www.pa.gov/agencies/revenue/ptrr"
    defined_for = StateCode.PA

    def formula_2025_01_01(tax_unit, period, parameters):
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        claimant_eligible = tax_unit.members(
            "pa_property_tax_or_rent_rebate_claimant_eligible", period
        )
        income = tax_unit("pa_property_tax_or_rent_rebate_income", period)
        rent_rebate_base = p.rent_rate * tax_unit(
            "pa_property_tax_or_rent_rebate_countable_rent", period
        )
        property_tax = add(tax_unit, period, ["real_estate_taxes"])

        return (
            tax_unit.any(claimant_eligible)
            & (income <= p.income_limit)
            & ((rent_rebate_base + property_tax) > 0)
        )

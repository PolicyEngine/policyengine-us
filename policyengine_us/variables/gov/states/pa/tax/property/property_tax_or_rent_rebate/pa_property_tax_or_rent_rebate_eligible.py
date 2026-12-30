from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.tax.property.property_tax_or_rent_rebate.pa_property_tax_or_rent_rebate_countable_rent import (
    _shared_claim,
)


class pa_property_tax_or_rent_rebate_designated_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Designated Pennsylvania Property Tax/Rent Rebate claimant"
    definition_period = YEAR
    defined_for = StateCode.PA
    documentation = (
        "Select one eligible spouse filing separately to claim for the home. "
        "The selected spouse's own assistance months determine qualifying rent. "
        "At equal incomes without a selection, the larger qualifying rent counts. "
        "When both qualify at different incomes, no selection or two selections "
        "leave the returns separate."
    )
    # Taxpayer Relief Act §1305(d)(2)
    reference = "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM"


class pa_property_tax_or_rent_rebate_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Pennsylvania Property Tax/Rent Rebate"
    definition_period = YEAR
    reference = "https://www.pa.gov/agencies/revenue/ptrr"
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        claimant_eligible = tax_unit.members(
            "pa_property_tax_or_rent_rebate_claimant_eligible", period
        )
        income = tax_unit("pa_property_tax_or_rent_rebate_income", period)
        rent_rebate_base = p.rent_rate * tax_unit(
            "pa_property_tax_or_rent_rebate_countable_rent", period
        )
        _, _, _, property_tax = _shared_claim(tax_unit, period, parameters)

        return (
            tax_unit.any(claimant_eligible)
            & (income <= p.income_limit)
            & ((rent_rebate_base + property_tax) > 0)
        )

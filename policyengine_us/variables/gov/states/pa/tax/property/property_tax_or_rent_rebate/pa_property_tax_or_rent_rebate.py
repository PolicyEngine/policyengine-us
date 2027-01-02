from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.tax.property.property_tax_or_rent_rebate.pa_property_tax_or_rent_rebate_countable_rent import (
    _shared_claim,
)


class pa_property_tax_or_rent_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania Property Tax/Rent Rebate"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.pa.gov/agencies/revenue/ptrr",
        # Taxpayer Relief Act, section 1304
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
    )
    defined_for = "pa_property_tax_or_rent_rebate_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        income = tax_unit("pa_property_tax_or_rent_rebate_income", period)
        rent_rebate_base = p.rent_rate * tax_unit(
            "pa_property_tax_or_rent_rebate_countable_rent", period
        )
        _, _, _, property_tax = _shared_claim(tax_unit, period, parameters)
        return min_(p.amount.calc(income), property_tax + rent_rebate_base)

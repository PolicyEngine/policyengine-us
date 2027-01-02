from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)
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
        base = p.amount.calc(income)
        rebate = min_(base, property_tax + rent_rebate_base)
        supplement = p.supplement
        county = household_county_str(tax_unit.household, period)
        in_city = (county == "PHILADELPHIA_COUNTY_PA") | tax_unit.household(
            "pa_property_tax_or_rent_rebate_in_pittsburgh_or_scranton", period
        )
        income_cents = np.rint(income.astype(np.float64) * 100)
        tax_cents = np.rint(property_tax.astype(np.float64) * 100)
        high_tax = tax_cents > income_cents * supplement.property_tax_share
        # Section 704(c) bars claimants with a rent rebate in the three cities.
        # Elsewhere section 1304(a)(2)(ii) asks only for the tax share.
        qualifies = (income_cents <= supplement.income_limit * 100) & where(
            in_city, rent_rebate_base == 0, high_tax
        )
        extra = min_(base * supplement.rate, max_(property_tax - rebate, 0))
        return (rebate + where(qualifies, extra, 0)) * (1 + p.bonus_rate)

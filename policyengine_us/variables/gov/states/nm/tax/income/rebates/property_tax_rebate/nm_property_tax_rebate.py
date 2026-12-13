from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income.rebates.property_tax_rebate.nm_property_tax_rebate_eligible import (
    joint_return_amount,
)


class nm_property_tax_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico property tax rebate"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF pages 17-21: NMSA 1978, Section 7-2-18.
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/HB0282.pdf#page=17",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=84",
    )
    defined_for = "nm_property_tax_rebate_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.rebates.property_tax
        person = tax_unit.members
        # PIT-RC line 16a includes subsidies paid to the landlord. Fall back
        # to rent entered directly when the person has no pre-subsidy amount.
        gross_rent = person("pre_subsidy_rent", period)
        rent = tax_unit.sum(where(gross_rent > 0, gross_rent, person("rent", period)))
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        qualifying_tax = joint_return_amount(
            tax_unit, period, property_tax + rent * p.rent_rate
        )
        income = joint_return_amount(
            tax_unit, period, tax_unit("nm_modified_gross_income", period)
        )
        max_liability = p.max_property_tax_liability.calc(income, right=True)
        rebate = max_(0, qualifying_tax - max_liability)
        filing_status = tax_unit("filing_status", period)
        # NMSA 7-2-18(E) and PIT-RC line 17c require separate filers
        # to halve the excess before applying the cap in subsection (H).
        separate = filing_status == filing_status.possible_values.SEPARATE
        rebate = where(separate, rebate / 2, rebate)
        return min_(rebate, p.max_amount[filing_status])

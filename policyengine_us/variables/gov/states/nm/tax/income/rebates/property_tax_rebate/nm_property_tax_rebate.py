from policyengine_us.model_api import *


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
    defined_for = StateCode.NM
    defined_for = "nm_property_tax_rebate_eligible"

    def formula(tax_unit, period, parameters):
        # Get property tax paid
        ptax_owner = add(tax_unit, period, ["real_estate_taxes"])
        # Get rent and multiply by 6%
        rent = add(tax_unit, period, ["rent"])
        p = parameters(period).gov.states.nm.tax.income.rebates.property_tax
        rent_percent = rent * p.rent_rate
        rent_and_ptax = ptax_owner + rent_percent
        # Get the maximum property tax liability
        agi = tax_unit("nm_modified_gross_income", period)
        max_liability = p.max_property_tax_liability.calc(agi, right=True)
        rebate = max_(0, rent_and_ptax - max_liability)
        filing_status = tax_unit("filing_status", period)
        # NMSA 7-2-18(E) and PIT-RC line 17c require separate filers
        # to halve the excess before applying the cap in subsection (H).
        separate = filing_status == filing_status.possible_values.SEPARATE
        rebate = where(separate, rebate / 2, rebate)
        return min_(rebate, p.max_amount[filing_status])

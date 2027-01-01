from policyengine_us.model_api import *


class in_homeowners_property_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana homeowner's residential property tax deduction"
    unit = USD
    definition_period = YEAR
    reference = "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3"
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income
        filing_status = tax_unit("filing_status", period)
        max_deduction = p.deductions.homeowners_property_tax.max[filing_status]
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        # IC 6-3.1-20-4(b): a filer cannot take this deduction and the Lake
        # County residential income tax credit for the same homestead. The
        # model claims the credit whenever the filer is eligible for it.
        claims_lake_county_credit = tax_unit(
            "in_lake_county_residential_income_tax_credit_eligible", period
        )
        return where(claims_lake_county_credit, 0, min_(property_tax, max_deduction))

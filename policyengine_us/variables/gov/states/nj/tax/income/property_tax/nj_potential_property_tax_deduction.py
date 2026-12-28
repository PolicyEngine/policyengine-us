from policyengine_us.model_api import *


class nj_potential_property_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey potential property tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3A-18 (renter deduction).
        "https://pub.njleg.gov/bills/2018/AL18/45_.HTM",
        # N.J.S.A. 54A:3A-17 and 54A:3A-19 (homeowner and combined deductions).
        "https://pub.njleg.gov/Bills/2024/PL24/88_.HTM",
    )
    defined_for = "nj_property_tax_deduction_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.deductions.property_tax

        rent = add(tax_unit, period, ["rent"])
        ptax = add(tax_unit, period, ["real_estate_taxes"])
        qualifying_rent = rent * p.qualifying_rent_fraction

        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        cohabitating = tax_unit("cohabitating_spouses", period)

        # Candidate: us-nj:property-tax-deduction-separate-renters
        # N.J.S.A. 54A:3A-18(b) gives separate filers half of the capped
        # renter deduction, including when they live apart.
        rent_share = where(
            separate & ~cohabitating,
            min_(qualifying_rent, p.limit) / 2,
            qualifying_rent,
        )

        # Separate filers sharing a home split the capped deduction once.
        shared_home_separate = separate & cohabitating
        return min_(ptax + rent_share, p.limit) / (1 + shared_home_separate)

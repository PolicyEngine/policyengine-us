from policyengine_us.model_api import *


class nj_staynj_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New Jersey Stay NJ Property Tax Credit program eligibility"
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54:4-8.75b, "Eligible claimant" (P.L. 2024, c. 88, s. 1)
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF#page=1",
        # FY2027 Appropriations Act: $200,000 limit for tax year 2025
        "https://pub.njleg.state.nj.us/Bills/2026/AL26/27_.PDF#page=261",
        "https://www.nj.gov/treasury/taxation/staynj/index.shtml",
    )
    defined_for = StateCode.NJ

    def formula_2024(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.staynj

        # Age 65+ for head or spouse
        greater_age = tax_unit("greater_age_head_spouse", period)
        age_eligible = greater_age >= p.age_threshold

        # P.L.2024, c.88 requires income "less than" the limit; the FY2027
        # Appropriations Act admits tax year 2025 income "not in excess of"
        # its limit.
        income = tax_unit("nj_property_tax_relief_income", period)
        if p.income_limit_inclusive:
            income_eligible = income <= p.income_limit
        else:
            income_eligible = income < p.income_limit

        # Must be homeowner (pays property taxes, not renter)
        pays_property_taxes = add(tax_unit, period, ["real_estate_taxes"]) > 0
        pays_rent = tax_unit("rents", period)
        is_homeowner = pays_property_taxes & ~pays_rent

        return age_eligible & income_eligible & is_homeowner

from policyengine_us.model_api import *


class nj_anchor_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New Jersey ANCHOR program eligibility"
    definition_period = YEAR
    reference = (
        "https://www.nj.gov/treasury/taxation/anchor/",
        # Division of Taxation: "The benefit is calculated using income on
        # line 29 of your 2025 NJ-1040"
        "https://www.nj.gov/treasury/taxation/anchor/calculated.shtml",
        # N.J.S.A. 54:4-8.58, "Gross income" (P.L. 2024, c. 88, s. 13)
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF#page=12",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.anchor

        # New Jersey gross income as NJ-1040 line 29 reports it, which nj_agi
        # computes: the head's and spouse's total income, without income New
        # Jersey does not tax (such as interest on federal obligations), less
        # the retirement exclusions. A dependent's income is on the
        # dependent's own return.
        gross_income = tax_unit("nj_agi", period)

        # Determine if homeowner or renter based on property taxes and rent
        pays_property_taxes = add(tax_unit, period, ["real_estate_taxes"]) > 0
        pays_rent = tax_unit("rents", period)
        is_homeowner = pays_property_taxes & ~pays_rent
        is_renter = pays_rent & ~pays_property_taxes

        # Check income eligibility based on tenure type
        homeowner_income_eligible = is_homeowner & (
            gross_income <= p.homeowner.income_limit.upper
        )
        renter_income_eligible = is_renter & (gross_income <= p.renter.income_limit)

        return homeowner_income_eligible | renter_income_eligible

from policyengine_us.model_api import *


class nj_anchor(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey ANCHOR benefit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nj.gov/treasury/taxation/anchor/",
        # Division of Taxation: "The benefit is calculated using income on
        # line 29 of your 2025 NJ-1040"
        "https://www.nj.gov/treasury/taxation/anchor/calculated.shtml",
        # N.J.S.A. 54:4-8.58, "Gross income" (P.L. 2024, c. 88, s. 13)
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF#page=12",
        # FY2026 Appropriations Act: tax year 2024 benefits are based on the
        # 2023 property tax amounts
        "https://pub.njleg.state.nj.us/Bills/2024/AL25/74_.PDF#page=281",
        # FY2027 Appropriations Act: tax year 2025 benefits are based on the
        # 2024 property tax amounts
        "https://pub.njleg.state.nj.us/Bills/2026/AL26/27_.PDF#page=260",
    )
    defined_for = "nj_anchor_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.anchor

        # New Jersey gross income as NJ-1040 line 29 reports it, which nj_agi
        # computes: the head's and spouse's total income, without income New
        # Jersey does not tax (such as interest on federal obligations), less
        # the retirement exclusions. A dependent's income is on the
        # dependent's own return.
        gross_income = tax_unit("nj_agi", period)

        # Determine if senior (age 65+ for head or spouse)
        greater_age = tax_unit("greater_age_head_spouse", period)
        is_senior = greater_age >= p.age_threshold

        # Determine if homeowner or renter
        property_taxes = add(tax_unit, period, ["real_estate_taxes"])
        pays_property_taxes = property_taxes > 0
        pays_rent = tax_unit("rents", period)
        is_homeowner = pays_property_taxes & ~pays_rent
        is_renter = pays_rent & ~pays_property_taxes

        # Determine income tier for homeowners
        lower_income = gross_income <= p.homeowner.income_limit.lower

        # Calculate homeowner benefit amounts
        homeowner_senior_amount = where(
            lower_income,
            p.homeowner.senior.amount.lower_income,
            p.homeowner.senior.amount.upper_income,
        )
        homeowner_non_senior_amount = where(
            lower_income,
            p.homeowner.non_senior.amount.lower_income,
            p.homeowner.non_senior.amount.upper_income,
        )
        homeowner_amount = where(
            is_senior, homeowner_senior_amount, homeowner_non_senior_amount
        )
        # Homeowner benefits do not exceed property taxes. In years the
        # appropriations act bases them on the prior year's property taxes
        # "assessed or as would have been assessed" on the principal
        # residence, a home with no prior-year taxes uses this year's.
        if p.homeowner.prior_year_property_tax_cap:
            prior_year_property_taxes = add(
                tax_unit, period.last_year, ["real_estate_taxes"]
            )
            cap_property_taxes = where(
                prior_year_property_taxes > 0,
                prior_year_property_taxes,
                property_taxes,
            )
        else:
            cap_property_taxes = property_taxes
        homeowner_amount = min_(homeowner_amount, cap_property_taxes)

        # Calculate renter benefit amounts
        renter_amount = where(
            is_senior, p.renter.senior.amount, p.renter.non_senior.amount
        )

        # Return benefit based on tenure type
        return where(is_homeowner, homeowner_amount, where(is_renter, renter_amount, 0))

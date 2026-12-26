from policyengine_us.model_api import *


class ar_liheap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Arkansas LIHEAP regular heating assistance"
    defined_for = StateCode.AR
    # Plan question 1.4 and sections 2.1-2.3: no categorical income bypass or
    # asset test; direct or indirect heating burden required.
    # PDF pages 5, 9-10
    reference = (
        "https://liheapch.acf.gov/docs/2026/state-plans/AR_Plan_2026.pdf#page=5",
        # Manual sections 4.8.1-4.8.2 and 6.1.
        # PDF pages 54-56, 73, 145
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=54",
        # FFY 2025 manual, PDF pages 63, 78
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=63",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("ar_liheap_household_size", period)
        income = spm_unit("ar_liheap_countable_income", period)
        income_limit = spm_unit("ar_liheap_income_limit", period)
        fuel = spm_unit("heating_type", period)
        heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
        expense = spm_unit("heating_expense", period)
        has_expense = spm_unit("has_heating_expense", period)
        subsidized = spm_unit.household("is_in_public_housing", period) | spm_unit(
            "receives_housing_assistance", period
        )
        # For subsidized heat included in rent, a positive expense represents
        # a verified excess charge. The general responsibility flag cannot
        # substitute for this surcharge. Unsubsidized rent needs no extra bill.
        rent_responsibility = ~subsidized | (expense > 0)
        # Appendix B (page 145) recognizes a separately billed source even
        # when the landlord supplies the primary heat. Only an explicit denial
        # overrides that bill, since the default flag checks primary heat alone.
        secondary_bill = spm_unit("ar_liheap_has_secondary_heating_bill", period)
        heating_responsibility = (
            where(heat_in_rent, rent_responsibility, has_expense) | secondary_bill
        )
        covered = spm_unit("ar_liheap_utility_bills_covered", period)
        # Figures 8 and 9 do not establish that an allowance reimburses
        # an excess charge for heat included in subsidized rent.
        surcharge = heat_in_rent & (expense > 0)
        restricted = spm_unit("ar_liheap_subsidy_cannot_apply_to_heating_bill", period)
        restricted = restricted | (
            ar_liheap_winter_grant_is_electric(spm_unit, period)
            & spm_unit("ar_liheap_subsidy_cannot_apply_to_electric_bill", period)
        )
        return (
            (~subsidized | ~covered | restricted | surcharge)
            & (size > 0)
            & (income <= income_limit)
            & (fuel != fuel.possible_values.NONE)
            & heating_responsibility
        )


def ar_liheap_winter_grant_is_electric(spm_unit, period):
    # Sections 4.8.2 and 6.1 tie the restriction to the bill getting the grant.
    primary = spm_unit("heating_type", period)
    secondary = spm_unit("ar_liheap_requested_secondary_heating_type", period)
    billed = spm_unit("ar_liheap_has_secondary_heating_bill", period)
    electric = primary.possible_values.ELECTRICITY
    return where(billed, secondary == electric, primary == electric)

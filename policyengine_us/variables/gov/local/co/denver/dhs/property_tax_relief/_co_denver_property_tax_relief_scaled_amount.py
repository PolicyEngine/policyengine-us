from policyengine_us.model_api import *


def co_denver_property_tax_relief_household_income(spm_unit, period):
    """Sum Denver property tax relief income across all SPM units in the household."""
    own_income = spm_unit("co_denver_property_tax_relief_income", period)
    household = spm_unit.household
    member_spm_income = household.members.spm_unit(
        "co_denver_property_tax_relief_income", period
    )
    member_spm_size = max_(household.members.spm_unit.nb_persons(), 1)
    combined = household.sum(member_spm_income / member_spm_size)
    single_unit = spm_unit.nb_persons() == household.nb_persons()
    return where(single_unit, own_income, combined)


def co_denver_property_tax_relief_applicants(spm_unit, period, payer):
    """Identify the housing payer and their married spouse in the SPM unit.

    Falls back to tax-unit head/spouse only when no member reports a
    qualifying payment (e.g., standalone tests without rent/property tax).
    """
    person = spm_unit.members
    has_payer = spm_unit.any(payer)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    spouse_of_payer = person.marital_unit.any(payer) & (
        head_or_spouse == person.marital_unit.any(payer & head_or_spouse)
    )
    return where(
        spm_unit.project(has_payer),
        payer | spouse_of_payer,
        head_or_spouse,
    )


def co_denver_property_tax_relief_has_elderly_or_disabled(spm_unit, period, payer):
    """Check whether a housing-type applicant (or spouse) meets age/disability rules."""
    holder = spm_unit.get_holder("has_co_denver_dhs_elderly_disabled")
    if period in holder.get_input_periods(spm_unit.simulation.branch_name):
        return spm_unit("has_co_denver_dhs_elderly_disabled", period)
    person = spm_unit.members
    applicant = co_denver_property_tax_relief_applicants(spm_unit, period, payer)
    elderly_or_disabled = person("is_co_denver_dhs_elderly", period) | person(
        "is_co_denver_dhs_disabled", period
    )
    return spm_unit.any(applicant & elderly_or_disabled)


def co_denver_property_tax_relief_household_eligible_units(spm_unit, period):
    """Count eligible SPM units in each household to cap at one rebate per dwelling."""
    household = spm_unit.household
    member_eligible = (
        household.members.spm_unit(
            "co_denver_property_tax_relief_homeowner_eligible", period
        )
        > 0
    ) | (
        household.members.spm_unit(
            "co_denver_property_tax_relief_renter_eligible", period
        )
        > 0
    )
    member_spm_size = max_(household.members.spm_unit.nb_persons(), 1)
    count = max_(
        1.0,
        np.round(household.sum(member_eligible.astype(float) / member_spm_size)),
    )
    single_unit = spm_unit.nb_persons() == household.nb_persons()
    return where(single_unit, 1.0, count)


def co_denver_property_tax_relief_scaled_amount(
    spm_unit, period, parameters, income_limit, maximum
):
    """Scale the Denver Property Tax Relief rebate between the base and maximum.

    The rebate rises from the base amount at the income limit to the maximum
    at zero income, in proportion to the share of the limit by which income
    falls short of it (D.R.M.C. 53-497(b) before May 1, 2026). The 2026
    guidelines keep the sliding scale but give no slope. Through tax year
    2024 the scaled amount is rounded to the nearest whole dollar, before the
    cap at property taxes or rent paid that the callers apply.
    """
    p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
    if period.start.year >= 2025:
        income = co_denver_property_tax_relief_household_income(spm_unit, period)
    else:
        income = spm_unit("co_denver_property_tax_relief_income", period)
    income_below_limit = max_(income_limit - income, 0)
    share_below_limit = np.divide(
        income_below_limit,
        income_limit,
        out=np.zeros_like(income_limit),
        where=income_limit > 0,
    )
    scaled_amount = p.base_amount + (maximum - p.base_amount) * min_(
        share_below_limit, 1
    )
    if p.rounds_to_whole_dollar:
        # Nearest whole dollar, with halves rounded up.
        return np.floor(scaled_amount + 0.5)
    return scaled_amount

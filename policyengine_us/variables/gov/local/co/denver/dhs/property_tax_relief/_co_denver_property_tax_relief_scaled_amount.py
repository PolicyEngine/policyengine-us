from policyengine_us.model_api import *


def co_denver_property_tax_relief_household_income(spm_unit, period):
    """Sum Denver property tax relief income across all SPM units in the household."""
    household = spm_unit.household
    member_spm_income = household.members.spm_unit(
        "co_denver_property_tax_relief_income", period
    )
    member_spm_size = max_(household.members.spm_unit.nb_persons(), 1)
    return household.sum(member_spm_income / member_spm_size)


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

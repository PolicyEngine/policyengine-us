from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_counted_housing_cost import (
    snap_housing_costs,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    counted_part,
    is_calculated,
    round_snap_amount,
    snap_rounding,
)


def excess_shelter_expense_deduction(
    spm_unit, period, parameters, net_income_pre_shelter, rounding
):
    """Shelter costs over half of income, or the homeless deduction if larger."""
    p = parameters(period).gov.usda.snap.income.deductions.excess_shelter_expense
    # Calculate uncapped shelter deduction as housing costs in excess of
    # income threshold.
    subtracted_income = round_snap_amount(
        p.income_share_disregard * net_income_pre_shelter, rounding.half_of_income
    )
    # Standard utility allowances are not expenses paid by or billed
    # to an ineligible member, so only actual housing and utility
    # costs are prorated (7 CFR 273.11(c)(2)(iii)). Rent counts by who pays
    # it. The utility bills name no payer.
    utility_allowance = spm_unit("snap_utility_allowance", period)
    counted_cost = spm_unit("snap_counted_housing_cost", period)
    # Where every bill counts at the same share, a state that rounds to cents rounds
    # that part of the whole cost once.
    interest, _, other_costs = snap_housing_costs(spm_unit, period)
    total_cost = spm_unit.sum(interest) + other_costs
    expense_share = spm_unit("snap_expense_counted_share", period)
    counted_cost = where(
        is_calculated(counted_cost, total_cost * expense_share),
        counted_part(total_cost, expense_share, rounding.shelter_costs),
        counted_cost,
    )
    utility_bills = counted_part(
        spm_unit("snap_actual_utility_expense", period),
        expense_share,
        rounding.shelter_costs,
    )
    housing_cost = counted_cost + utility_bills + utility_allowance
    shelter_costs = round_snap_amount(housing_cost, rounding.shelter_costs)
    uncapped_ded = round_snap_amount(
        max_(shelter_costs - subtracted_income, 0), rounding.amount
    )
    # Calculate capped deduction based on state group parameter.
    state_group = spm_unit.household("snap_region_str", period)
    ded_cap = p.cap[state_group]
    capped_ded = min_(uncapped_ded, ded_cap)
    has_elderly_disabled = spm_unit("has_snap_elderly_disabled_member", period)
    # Cap for all but elderly/disabled people and add utility allowance.
    non_homeless_shelter_deduction = where(
        has_elderly_disabled, uncapped_ded, capped_ded
    )
    # Homeless shelter deduction is flat and has no utility component.
    state = spm_unit.household("state_code_str", period)
    homeless_deduction = round_snap_amount(
        p.homeless.deduction * p.homeless.available[state], rounding.homeless_shelter
    )
    return where(
        spm_unit.household("is_homeless", period)
        & (housing_cost > 0)
        & (homeless_deduction > non_homeless_shelter_deduction),
        homeless_deduction,
        non_homeless_shelter_deduction,
    )


class snap_excess_shelter_expense_deduction(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = (
        "Excess shelter expense deduction for calculating SNAP benefit amount"
    )
    label = "SNAP shelter deduction"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#e-6",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        net_income_pre_shelter = spm_unit("snap_net_income_pre_shelter", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return excess_shelter_expense_deduction(
            spm_unit, period, parameters, net_income_pre_shelter, rounding
        )

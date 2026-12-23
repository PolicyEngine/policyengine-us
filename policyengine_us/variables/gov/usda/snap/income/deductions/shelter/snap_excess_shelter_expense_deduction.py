from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    round_to_snap_dollar,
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
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)(A)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.income.deductions.excess_shelter_expense
        # Calculate uncapped shelter deduction as housing costs in excess of
        # income threshold.
        net_income_pre_shelter = spm_unit("snap_net_income_pre_shelter", period)
        subtracted_income = p.income_share_disregard * net_income_pre_shelter
        expense_share = spm_unit("snap_expense_counted_share", period)
        # Standard utility allowances are not expenses paid by or billed
        # to an ineligible member, so only actual housing costs are
        # prorated (7 CFR 273.11(c)(2)(iii)).
        utility_allowance = spm_unit("snap_utility_allowance", period)
        housing_cost = (
            expense_share * add(spm_unit, period, ["housing_cost"]) + utility_allowance
        )
        uncapped_ded = max_(housing_cost - subtracted_income, 0)
        # Calculate capped deduction based on state group parameter.
        state_group = spm_unit.household("snap_region_str", period)
        ded_cap = p.cap[state_group]
        capped_ded = min_(uncapped_ded, ded_cap)
        has_elderly_disabled = spm_unit("has_snap_elderly_disabled_member", period)
        # Cap for all but elderly/disabled people and add utility allowance.
        # A state may keep the cents of each shelter cost and round the final
        # deduction (7 CFR 273.10(e)(1)(ii)(B)), as here.
        non_homeless_shelter_deduction = round_to_snap_dollar(
            where(has_elderly_disabled, uncapped_ded, capped_ded)
        )
        # Homeless shelter deduction is flat and has no utility component.
        state = spm_unit.household("state_code_str", period)
        homeless_deduction = round_to_snap_dollar(
            p.homeless.deduction * p.homeless.available[state]
        )
        return where(
            spm_unit.household("is_homeless", period)
            & (housing_cost > 0)
            & (homeless_deduction > non_homeless_shelter_deduction),
            homeless_deduction,
            non_homeless_shelter_deduction,
        )

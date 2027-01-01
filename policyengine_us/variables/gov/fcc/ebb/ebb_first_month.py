from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc._first_qualifying_month import (
    MEALS,
    NO_MONTH,
    entered,
    first_month,
    first_month_of_lifeline_programs,
    first_month_of_meals,
    reported,
)


def ebb_start(spm_unit, period, parameters):
    first = spm_unit("ebb_first_month", period)
    if not has_input_for_period(spm_unit.simulation, "ebb_first_month", period):
        return first
    own = reported(spm_unit, "ebb_first_month", period)
    if own.all():
        return first
    return where(own, first, ebb_first_month.formula(spm_unit, period, parameters))


class ebb_first_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    default_value = 1
    label = "First qualifying month for the Emergency Broadband Benefit"
    documentation = (
        "January is 1. Income, a yearly benefit, independent school meal "
        "approval or entered eligibility qualifies the household from January. "
        "Enter 1 if enrolled before the reported benefit began to include "
        "all funded months. EBB payments use the household's own qualifying "
        "month when blank."
    )
    reference = "https://www.law.cornell.edu/cfr/text/47/54.1606"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.fcc.ebb
        amounts = [
            parameters(month.stop).gov.fcc.ebb.amount
            for month in period.get_subperiods(MONTH)
        ]
        funded = [amount.standard > 0 or amount.tribal > 0 for amount in amounts]
        if (
            period.start.month != 1
            or not any(funded)
            or p.prior_enrollment_required
            or has_input_for_period(spm_unit.simulation, "is_ebb_eligible", period)
        ):
            return np.ones(spm_unit.count, dtype=int)
        programs = p.categorical_eligibility
        listed = [
            name for name in programs if name not in ("is_lifeline_eligible", MEALS)
        ]
        first = first_month(spm_unit, period, listed, parameters)
        if "is_lifeline_eligible" in programs:
            lifeline = first_month_of_lifeline_programs(spm_unit, period, parameters)
            first = min_(first, lifeline)
        if MEALS in programs:
            first = min_(first, first_month_of_meals(spm_unit, period, parameters))
        # Another home's entry stores false for a blank, so test the income too.
        blank = ~reported(spm_unit, "is_lifeline_income_eligible", period)
        limit = np.float32(parameters(period).gov.fcc.lifeline.fpg_limit)
        all_year = (
            spm_unit("is_lifeline_income_eligible", period)
            | (blank & (spm_unit("fcc_fpg_ratio", period) <= limit))
            | spm_unit("enrolled_in_ebb", period)
            | entered(spm_unit, "lifeline", period)
            | entered(spm_unit, "is_lifeline_eligible", period)
        )
        return where(all_year | (first == NO_MONTH), 1, first)

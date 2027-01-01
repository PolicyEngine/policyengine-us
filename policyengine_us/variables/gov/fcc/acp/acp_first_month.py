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


def acp_start(spm_unit, period, parameters):
    first = spm_unit("acp_first_month", period)
    if not has_input_for_period(spm_unit.simulation, "acp_first_month", period):
        return first
    own = reported(spm_unit, "acp_first_month", period)
    if own.all():
        return first
    return where(own, first, acp_first_month.formula(spm_unit, period, parameters))


class acp_first_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    default_value = 1
    label = "First qualifying month for the Affordable Connectivity Program"
    documentation = (
        "January is 1. Income, a yearly benefit, independent school meal "
        "approval or entered eligibility qualifies the household from January. "
        "Enter 1 if already enrolled in January before the reported benefit began. "
        "ACP payments use the household's own qualifying month when blank."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/47/54.1806",
        "https://www.law.cornell.edu/uscode/text/47/1752",
    )

    def formula(spm_unit, period, parameters):
        fcc = parameters(period).gov.fcc
        amounts = [
            parameters(month).gov.fcc.acp.amount
            for month in period.get_subperiods(MONTH)
        ]
        funded = [amount.standard > 0 or amount.tribal > 0 for amount in amounts]
        # is_acp_eligible has its own rule for a year with a closed enrollment.
        if (
            period.start.month != 1
            or not all(funded)
            or has_input_for_period(spm_unit.simulation, "is_acp_eligible", period)
        ):
            return np.ones(spm_unit.count, dtype=int)
        programs = fcc.acp.categorical_eligibility
        listed = [name for name in programs if name not in ("lifeline", MEALS)]
        first = min_(
            first_month(spm_unit, period, listed, parameters),
            first_month_of_lifeline_programs(spm_unit, period, parameters),
        )
        if MEALS in programs:
            first = min_(first, first_month_of_meals(spm_unit, period, parameters))
        all_year = (
            (spm_unit("fcc_fpg_ratio", period) <= fcc.acp.fpg_limit)
            | spm_unit("is_lifeline_income_eligible", period)
            | spm_unit("enrolled_in_ebb", period)
            | entered(spm_unit, "lifeline", period)
            | entered(spm_unit, "is_lifeline_eligible", period)
        )
        return where(all_year | (first == NO_MONTH), 1, first)

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.fcc._first_qualifying_month import (
    NO_MONTH,
    first_month_of_lifeline_programs,
)
from policyengine_us.variables.gov.fcc.lifeline.is_lifeline_income_eligible import (
    california_months,
    lifeline_ratio,
)


class lifeline_first_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    default_value = 1
    label = "First qualifying month for Lifeline (enter 1 for earlier enrollment)"
    documentation = (
        "January is 1. Income, a yearly benefit or entered eligibility counts "
        "from January. Enter 1 if enrolled in January before the reported "
        "benefit began. Discounts infer the start for each blank household."
    )
    reference = (
        "https://www.ecfr.gov/current/title-47/section-54.409#p-54.409(a)(2)",
        "https://www.ecfr.gov/current/title-47/section-54.405#p-54.405(a)",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("lifeline_inferred_first_month", period)


def coverage_start(spm_unit, period):
    """A supplied array includes January defaults for households with no entry."""
    name = "lifeline_first_month"
    first = spm_unit(name, period)
    if has_input_for_period(spm_unit.simulation, name, period):
        own = reported(spm_unit, name, period)
        if not own.all():
            return where(own, first, spm_unit("lifeline_inferred_first_month", period))
    return first


class lifeline_inferred_first_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    default_value = 1
    label = "First month of Lifeline eligibility from income or program participation"
    reference = "https://www.ecfr.gov/current/title-47/section-54.409"

    def formula(spm_unit, period, parameters):
        january = np.ones(spm_unit.count, dtype=int)
        if period.start.month != 1 or period.start.year < FIRST_MODELED_YEAR:
            return january
        # Entered eligibility also works before the income data begin.
        all_year = reported(spm_unit, "is_lifeline_eligible", period) | reported(
            spm_unit, "is_lifeline_categorically_eligible", period
        )
        if all_year.all():
            return january
        # Includes the Texas and California income tests.
        all_year |= spm_unit("is_lifeline_income_eligible", period)
        # Core fills blank rows with false when another home reports eligibility.
        if has_input_for_period(
            spm_unit.simulation, "is_lifeline_income_eligible", period
        ):
            blank = ~reported(spm_unit, "is_lifeline_income_eligible", period)
            if blank.any():
                gov = parameters(period).gov
                ratio, supplied = lifeline_ratio(spm_unit, period)
                limit = where(
                    spm_unit.household("state_code_str", period) == "TX",
                    gov.states.tx.uct.lifeline.fpg_limit,
                    gov.fcc.lifeline.fpg_limit,
                ).astype(np.float32)
                months = california_months(
                    spm_unit, period, parameters, ratio, supplied
                )
                all_year |= blank & ((ratio <= limit) | (months > 0))
        if all_year.all():
            return january
        first = first_month_of_lifeline_programs(spm_unit, period, parameters)
        return where(all_year | (first == NO_MONTH), 1, first)

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.fcc._first_qualifying_month import (
    NO_MONTH,
    first_month_of_lifeline_programs,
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
        "benefit began. If one household enters a month, supply it for every "
        "household because blanks then count as January."
    )
    reference = (
        "https://www.ecfr.gov/current/title-47/section-54.409#p-54.409(a)(2)",
        "https://www.ecfr.gov/current/title-47/section-54.405#p-54.405(a)",
    )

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
        if all_year.all():
            return january
        first = first_month_of_lifeline_programs(spm_unit, period, parameters)
        return where(all_year | (first == NO_MONTH), 1, first)

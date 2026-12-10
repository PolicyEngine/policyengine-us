from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.dol.unemployment_insurance.ny_ui_claim_effective_day import (
    ny_ui_parameter_at_day,
)


class ny_ui_benefit_week_start_day(Variable):
    """Day of the modeled year on which the representative benefit week starts.

    January 1 is day 1. Zero uses the original claim's effective day.
    Supply a later benefit week for an existing claim when the maximum rate
    changes. The annual benefit estimate uses this representative week's
    rate for all modeled weeks; it does not schedule individual payments.
    """

    value_type = int
    entity = Person
    label = "New York UI benefit week start day of the year"
    unit = "day"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/590",
        "https://dol.ny.gov/MBR",
    )


def ny_ui_maximum_benefit_rate(person, period, parameters):
    week_start = person("ny_ui_benefit_week_start_day", period)
    claim_day = person("ny_ui_claim_effective_day", period)
    # Omitted dates use the original claim day, including when other people
    # in the same situation supply an explicit representative benefit week.
    day = where(week_start == 0, claim_day, week_start)
    return ny_ui_parameter_at_day(period, parameters, day, "benefit", "max_amount")

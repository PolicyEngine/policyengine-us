from policyengine_us.model_api import *


class az_ui_max_weeks(Variable):
    """Maximum full-benefit weeks used to calculate the benefit-year award."""

    value_type = int
    entity = Person
    label = "Arizona UI maximum full-benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/23/00780.htm"

    def formula_2026(person, period, parameters):
        day_of_year = person("az_ui_benefit_determination_day", period)
        last_day_offset = (period.stop.date - period.start.date).days
        offsets = clip(day_of_year - 1, 0, last_day_offset)
        distinct_offsets, inverse = np.unique(offsets, return_inverse=True)

        # The rate changes when OEO publishes the final month of a quarter.
        weeks_by_day = []
        for offset in distinct_offsets:
            instant = period.start.offset(int(offset), "day")
            p = parameters(instant).gov.states.az.des.unemployment_insurance.duration
            weeks_by_day.append(p.weeks.calc(p.state_unemployment_rate))

        return np.asarray(weeks_by_day)[inverse]

from policyengine_us.model_api import *


def weekly_care_hours(person, year):
    # A weekly input in another household can suppress the calculated hours.
    return max_(
        person("childcare_hours_per_week", year),
        person("childcare_days_per_week", year)
        * person("childcare_hours_per_day", year),
    )


class nc_scca_level_of_care(Variable):
    value_type = float
    entity = Person
    label = "North Carolina SCCA share of the full-time market rate"
    definition_period = MONTH
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=23",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-16-BLACK-CN-26-05-Payment-Policies.pdf#page=3",
    )

    def formula(person, period, parameters):
        if period.start >= (2026, 5, 1):
            p = parameters(period).gov.states.nc.ncdhhs.scca
            year = period.this_year
            hours = weekly_care_hours(person, year)
            school_age = person("nc_scca_is_school_age", year)
            # Fractional hours above each upper limit enter the next band.
            return where(
                (hours > 0) & ~school_age, p.level_of_care.calc(hours, right=True), 1
            )
        return np.ones(person.count)

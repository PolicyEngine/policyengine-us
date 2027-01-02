from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class DEPOCAgeGroup(Enum):
    INFANT = "Infant"
    TODDLER = "Toddler"
    PRESCHOOL = "Preschool"
    SCHOOL_AGE_FULL_TIME = "School Age Full-time"
    SCHOOL_AGE_PART_TIME = "School Age Part-time"
    NONE = "None"


class de_poc_age_group(Variable):
    value_type = Enum
    entity = Person
    possible_values = DEPOCAgeGroup
    default_value = DEPOCAgeGroup.NONE
    definition_period = MONTH
    label = "Delaware Purchase of Care child care age group"
    defined_for = "de_poc_eligible_child"
    reference = "https://web.archive.org/web/20260614012446/https://dhss.delaware.gov/dss/childcr/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dss.poc
        age = person("age_in_month", period)
        base_group = p.age_group.calc(age)
        year = period.this_year
        hours_per_day = person("childcare_hours_per_day", year)
        # Use a five-day week only when the schedule omits days.
        days = where(
            reported(person, "childcare_days_per_week", year),
            person("childcare_days_per_week", year),
            5,
        )
        weekly = person("childcare_hours_per_week", year)
        use_weekly = ~reported(person, "childcare_hours_per_day", year) & (days > 0)
        hours_per_day = where(
            use_weekly, weekly / where(days > 0, days, 1), hours_per_day
        )
        school_age = DEPOCAgeGroup.SCHOOL_AGE_FULL_TIME.index
        is_school_age_part_time = (base_group == school_age) & (
            hours_per_day < p.full_time_hours_per_day
        )
        return where(
            is_school_age_part_time,
            DEPOCAgeGroup.SCHOOL_AGE_PART_TIME,
            base_group,
        )

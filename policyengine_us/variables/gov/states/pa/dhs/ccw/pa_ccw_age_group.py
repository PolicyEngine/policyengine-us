from policyengine_us.model_api import *


class PACCWAgeGroup(Enum):
    INFANT = "Infant"
    YOUNG_TODDLER = "Young Toddler"
    OLD_TODDLER = "Old Toddler"
    PRE_SCHOOL = "Pre-School"
    SCHOOL_AGE = "School Age"


class pa_ccw_age_group(Variable):
    value_type = Enum
    entity = Person
    possible_values = PACCWAgeGroup
    default_value = PACCWAgeGroup.PRE_SCHOOL
    definition_period = MONTH
    label = "Pennsylvania CCW MCCA age group"
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=4",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/documents/ocdel/c_263532.pdf#page=14",
    )

    def formula(person, period, parameters):
        year = period.this_year
        # Core pads missing monthly ages with zero when a sibling supplies one.
        # The per-person marker preserves an explicit zero for a newborn.
        has_monthly_age = person("medicaid_ltss_monthly_age_explicit_marker", period)
        birth_year = person("birth_year", year)
        birth_month = person("social_security_birth_month", year)
        has_birth_date = (
            person("medicaid_ltss_birth_year_explicit_marker", year)
            & (birth_year > 0)
            & (birth_month >= 1)
            & (birth_month <= MONTHS_IN_YEAR)
        )
        # Section 408.7 counts calendar months regardless of the day of birth.
        months_since_birth = (
            (period.start.year - birth_year) * MONTHS_IN_YEAR
            + period.start.month
            - birth_month
        )
        age_in_months = select(
            [has_monthly_age, has_birth_date],
            [person("monthly_age", period) * MONTHS_IN_YEAR, months_since_birth],
            default=person("age", year) * MONTHS_IN_YEAR,
        )
        p = parameters(period).gov.states.pa.dhs.ccw.age_group
        return p.months.calc(age_in_months)

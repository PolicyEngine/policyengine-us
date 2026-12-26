from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import monthly_age_entered_in_month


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
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3270/055_3270.pdf#page=7",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/documents/ocdel/c_263532.pdf#page=14",
    )

    def formula(person, period, parameters):
        year = period.this_year
        # An age entered for this month comes first, including zero for a newborn.
        # It is the age the child reaches during the month. An age entered for
        # another month doesn't count.
        has_monthly_age = monthly_age_entered_in_month(person, period)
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
        # A yearly age covers twelve months. Use the level that a child of that
        # age has in every month except the one of the birthday.
        yearly_age = person("age", year)
        months_from_yearly_age = max_(
            yearly_age * MONTHS_IN_YEAR, np.floor(yearly_age) * MONTHS_IN_YEAR + 1
        )
        age_in_months = select(
            [has_monthly_age, has_birth_date],
            [person("age_in_month", period) * MONTHS_IN_YEAR, months_since_birth],
            default=months_from_yearly_age,
        )
        p = parameters(period).gov.states.pa.dhs.ccw.age_group
        return p.months.calc(age_in_months)

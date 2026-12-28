from policyengine_us.model_api import *


class INCCDFAgeGroup(Enum):
    INFANT = "Infant"
    TODDLER = "Toddler"
    THREE_TO_FIVE = "Three, four, or five years"
    KINDERGARTEN = "Kindergarten"
    SCHOOL_AGE_BEFORE_AFTER = "School age before and after"
    SCHOOL_AGE_OTHER = "School age all other"


class in_ccdf_age_group(Variable):
    value_type = Enum
    entity = Person
    possible_values = INCCDFAgeGroup
    default_value = INCCDFAgeGroup.INFANT
    definition_period = MONTH
    defined_for = StateCode.IN
    label = "Indiana CCDF age group"
    documentation = (
        "June and July stand for the summer break, when school-age children take "
        "the School Age Other rate. Enter the group for a shorter school break, "
        "for evening or weekend care, or for half-day kindergarten."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=15",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.age_group
        age_months = person("age", period.this_year) * MONTHS_IN_YEAR
        school_status = person("in_ccdf_school_status", period)
        statuses = school_status.possible_values
        month = period.start.month
        # A child of five in all-day kindergarten is a school-age child.
        in_school_at_five = (age_months >= p.school_entry_min_months) & (
            school_status == statuses.IN_SCHOOL
        )
        three_to_five = (age_months < p.preschool_max_months) & ~in_school_at_five
        kindergarten = (age_months >= p.preschool_max_months) & (
            age_months < p.kindergarten_max_months
        )
        if p.kindergarten_ends_at_school_start:
            # From October 4, 2026, only a child who hasn't started school, and
            # only until August. Without an entry, a child of six is in school.
            kindergarten = (
                kindergarten
                & (school_status == statuses.NOT_STARTED)
                & (month < p.school_start_month)
            )
        on_break = p.school_break.start_month <= month <= p.school_break.end_month
        return select(
            [
                age_months < p.infant_max_months,
                age_months < p.toddler_max_months,
                three_to_five,
                kindergarten,
            ],
            [
                INCCDFAgeGroup.INFANT,
                INCCDFAgeGroup.TODDLER,
                INCCDFAgeGroup.THREE_TO_FIVE,
                INCCDFAgeGroup.KINDERGARTEN,
            ],
            default=(
                INCCDFAgeGroup.SCHOOL_AGE_OTHER
                if on_break
                else INCCDFAgeGroup.SCHOOL_AGE_BEFORE_AFTER
            ),
        )

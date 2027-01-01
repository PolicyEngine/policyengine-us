from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)

entry_or_calculated = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates._child_entries"
).entry_or_calculated

DAYS_IN_YEAR = 365.25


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
        "the School Age Other rate. in_ccdf_has_nontraditional_care gives it for "
        "evening or weekend care. Enter the group for a shorter school break or "
        "for a child of five in half-day kindergarten, which has the Kindergarten "
        "rate through September 2026 and the rate for ages three to five after "
        "that. From October 2026, don't enter KINDERGARTEN for a child of six who "
        "already goes to school, a kindergarten included: that child is in the "
        "School Age group. An entered group outranks the school entries."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=15",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
    )

    def formula(person, period, parameters):
        return INCCDFAgeGroup.encode(calculated_age_group(person, period, parameters))


def calculated_age_group(person, period, parameters):
    p = parameters(period).gov.states["in"].fssa.ccdf.age_group
    age_months = each_age_in_month(person, period) * MONTHS_IN_YEAR
    month = period.start.month
    school_status = known_school_status(person, period, p.school_start_month)
    # A child in all-day kindergarten is a school-age child, one who started
    # early included.
    three_to_five = (age_months < p.preschool_max_months) & (
        school_status != "IN_SCHOOL"
    )
    kindergarten = (age_months >= p.preschool_max_months) & (
        age_months < p.kindergarten_max_months
    )
    # The rules that began on October 14, 2024 and October 4, 2026 cover 18 and 28
    # of the month's 31 days. So read them on the month's last day.
    month_end = parameters(str(period.stop)).gov.states["in"].fssa.ccdf.age_group
    if month_end.kindergarten_ends_at_school_start:
        # Only a child who hasn't started school, and only until August of the
        # year that the child turns six. Without an entry, a child of six is in
        # school.
        years_since_six = (age_months - p.preschool_max_months) / MONTHS_IN_YEAR
        # An age entered for the month is the age on its first day. A yearly
        # age stands for the age on January 1 in every month. Half a day more
        # keeps a child born on January 1 in the new year.
        has_monthly_age = person(
            "medicaid_ltss_monthly_age_explicit_marker", period
        ) | reported(person, "age_in_month", period)
        days_of_the_year = period.start.date.timetuple().tm_yday - 1
        days_since_new_year = where(has_monthly_age, days_of_the_year, 0) + 0.5
        birth_year = person("birth_year", period.this_year)
        turned_six_this_year = where(
            reported(person, "birth_year", period.this_year),
            period.start.year - birth_year == p.preschool_max_months / MONTHS_IN_YEAR,
            years_since_six * DAYS_IN_YEAR <= days_since_new_year,
        )
        kindergarten = (
            kindergarten
            & (school_status == "NOT_STARTED")
            & turned_six_this_year
            & (month < p.school_start_month)
        )
    on_break = p.school_break.start_month <= month <= p.school_break.end_month
    takes_other_rate = on_break | person("in_ccdf_has_nontraditional_care", period)
    if not month_end.school_age_other_covers_part_time_care:
        takes_other_rate &= ~person("in_ccdf_has_part_time_voucher", period)
    return np.select(
        [
            age_months < p.infant_max_months,
            age_months < p.toddler_max_months,
            three_to_five,
            kindergarten,
            takes_other_rate,
        ],
        ["INFANT", "TODDLER", "THREE_TO_FIVE", "KINDERGARTEN", "SCHOOL_AGE_OTHER"],
        default="SCHOOL_AGE_BEFORE_AFTER",
    )


def known_school_status(person, period, school_start_month):
    """in_ccdf_school_status or, without one, what is_in_k12_school shows.

    School counts as all day. In 2019, 96 percent of Indiana's kindergartners in
    public schools attended all day (Gibbs, Wikle and Wilson, "A Matter of Time?",
    table C1). Enter in_ccdf_age_group for half-day kindergarten.
    """
    year = period.this_year
    status = person("in_ccdf_school_status", period).decode_to_str().astype(str)
    in_school = person("is_in_k12_school", year)
    # The entry is for the year. From January through July, a child under six
    # who is in school that year may not start until August.
    counts = reported(person, "is_in_k12_school", year) & (
        ~in_school | (period.start.month >= school_start_month)
    )
    from_year = np.where(in_school, "IN_SCHOOL", "NOT_STARTED")
    return np.where((status == "UNKNOWN") & counts, from_year, status)


def child_age_group(person, period, parameters):
    return entry_or_calculated(
        person,
        "in_ccdf_age_group",
        period,
        lambda: calculated_age_group(person, period, parameters),
    )

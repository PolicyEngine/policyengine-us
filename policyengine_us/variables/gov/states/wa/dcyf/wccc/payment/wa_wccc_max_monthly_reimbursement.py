from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.wccc.payment.wa_wccc_center_age_group import (
    WAWCCCCenterAgeGroup,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.payment.wa_wccc_day_type import (
    WAWCCCDayType,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.payment.wa_wccc_family_home_age_group import (
    WAWCCCFamilyHomeAgeGroup,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.payment.wa_wccc_provider_type import (
    WAWCCCProviderType,
)


class wa_wccc_approved_activity_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    quantity_type = STOCK
    defined_for = StateCode.WA
    default_value = -1
    label = "Washington WCCC monthly approved hours (shared hours with two parents)"
    documentation = (
        "If you work and attend college part time, enter your monthly hours of "
        "work and approved study combined. If two parents or guardians live with "
        "the child, each student enters only the hours when both are working or "
        "in approved study. This applies whether married or unmarried, on one "
        "tax return or two. A parent whom the state finds unable to care for "
        "the child, for example because of a disability, counts as busy at all "
        "hours, so the student then enters all of their own. Count only study "
        "approved by the state. Part-time "
        "courses require an average of at least 20 hours of employment or 16 "
        "hours of work-study a week (WAC 110-15-0045). Enter the hours on "
        "which the current authorization rests. For a child below school age "
        "they don't fall during the eligibility period when activity falls, "
        "unless you ask for less care or extra care was approved for some "
        "months only (WAC 110-15-0190(1)). If two family homes share the care, "
        "enter the authorized units on the child, because the full-time "
        "package takes 110 hours with one provider. "
        "Leave hours blank or enter -1 to use work hours. "
        "A monthly entry covers only that month. Enter hours for each month "
        "they apply or once for the year. If you also enter a yearly amount, "
        "a monthly entry lasts until the next entered month or year end."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0045",
    )

    # Core carries an entry over to later months unless this method is defined.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)


def has_part_time_activity(person, period, full_time_hours):
    """Return part-time status by reported activity and by work alone."""
    year = period.this_year
    hours = person("weekly_hours_worked_before_lsr", year)
    other_activity = (
        person("is_full_time_student", year)
        | person("is_in_k12_school", year)
        | person("wa_wccc_high_school_parent", period)
        | person("is_disabled", year)
    )
    work_below = hours * WEEKS_IN_YEAR < full_time_hours * MONTHS_IN_YEAR
    reported = False
    below_limit = work_below
    if (period.start.year, period.start.month) >= (2023, 7):
        approved = person("wa_wccc_approved_activity_hours", period)
        studying = person("is_part_time_college_student", year)
        reported = studying & (approved >= 0)
        below_limit = where(reported, approved < full_time_hours, work_below)
    parent = person("is_tax_unit_head_or_spouse", year) & ~other_activity
    below = parent & ((hours > 0) | reported) & below_limit
    work_only = parent & (hours > 0) & work_below
    return person.tax_unit.any(below), person.tax_unit.any(work_only)


class wa_wccc_max_monthly_reimbursement(Variable):
    value_type = float
    entity = Person
    label = "Washington WCCC maximum monthly reimbursement per child"
    documentation = (
        "For family home care, enter childcare_attending_days_per_month and "
        "childcare_hours_per_day. Without daily hours, the model uses ten "
        "hours per full day and five per half day to estimate whether the "
        "schedule can reach the full-time threshold."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "wa_wccc_eligible_child"
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0200",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0205",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0240",
    )

    def formula(person, period, parameters):
        rates = parameters(period).gov.states.wa.dcyf.wccc.rates
        units = rates.monthly_units
        day_type = person("wa_wccc_day_type", period)
        is_full_day = day_type == WAWCCCDayType.FULL_DAY

        # Without a reported authorization estimate the standard package.
        # A projected schedule under WAC 110-15-0190(4) replaces it in full.
        full = person("wa_wccc_authorized_full_day_units", period)
        half = person("wa_wccc_authorized_half_day_units", period)
        partial = person("wa_wccc_authorized_partial_day_units", period)
        scheduled = (full >= 0) | (half >= 0) | (partial >= 0)

        def schedule_amount(daily):
            return (
                max_(full, 0) * daily.FULL_DAY
                + max_(half, 0) * daily.HALF_DAY
                + max_(partial, 0) * daily.PARTIAL_DAY
            )

        # WAC 110-15-0190(7): below 110 hours of activity a month, the units are
        # the days of care. Without entered days, half and partial days count
        # once for each weekday instead of the full-time package.
        part_time, part_time_work = has_part_time_activity(
            person, period, units.full_time_activity_hours
        )
        days = person("childcare_attending_days_per_month", period.this_year)
        has_days = days > 0

        # WAC 110-15-0190(4)(b) and (7): a family home with less than 110 hours of
        # care a month is paid for the days of care. Without entered hours a day
        # counts as long as it can be, so a schedule that may reach 110 hours keeps
        # the full monthly unit.
        entered = person("childcare_hours_per_day", period.this_year)
        longest = where(
            is_full_day,
            units.family_home_longest_day.FULL_DAY,
            units.family_home_longest_day.HALF_DAY,
        )
        care_hours = days * where(entered > 0, entered, longest)
        # Twenty-two full days of at least five hours always reach 110 hours.
        full_unit_by_days = is_full_day & (days >= units.family_home_full_days)
        few_days = (
            (day_type != WAWCCCDayType.PARTIAL_DAY)
            & (days > 0)
            & ~full_unit_by_days
            & (
                np.rint(care_hours * 100)
                < np.rint(units.family_home_full_time_care_hours * 100)
            )
        )

        center_region = person.household("wa_wccc_center_region", period)
        center_age = person("wa_wccc_center_age_group", period)
        center_days = where(is_full_day, units.center_full_days, units.center_half_days)
        center_rates = rates.center[center_region][center_age]
        summer_center = (
            (period.start.month in units.summer_months)
            & is_full_day
            & (center_age == WAWCCCCenterAgeGroup.SCHOOL_AGE)
        )
        center_monthly = select(
            [
                scheduled,
                part_time & has_days,
                part_time & ~is_full_day,
                summer_center,
            ],
            [
                schedule_amount(center_rates),
                center_rates[day_type] * days,
                center_rates[day_type] * units.center_full_days,
                center_rates.HALF_DAY * units.center_summer_half_days,
            ],
            default=center_rates[day_type] * center_days,
        )

        family_home_region = person.household("wa_wccc_region", period)
        family_home_age = person("wa_wccc_family_home_age_group", period)
        family_home_rates = rates.family_home[family_home_region][family_home_age]
        # WAC 110-15-0190(4)(a): study can raise the family-home package only
        # with enough scheduled care. Each full day guarantees five hours.
        hours_per_day = person("childcare_hours_per_day", period.this_year)
        full_time_care = where(
            hours_per_day > 0,
            hours_per_day * days >= units.full_time_activity_hours,
            is_full_day & (days >= units.family_home_full_days),
        )
        family_part_time = part_time | (has_days & ~full_time_care & part_time_work)
        # A school-age partial day represents the full-time unit under
        # WAC 110-15-0190(6). Schedule-based units use the full-day count as
        # an estimate when only the day type is available.
        is_full_time_partial_day = (day_type == WAWCCCDayType.PARTIAL_DAY) & (
            family_home_age == WAWCCCFamilyHomeAgeGroup.SCHOOL_AGE
        )
        # WAC 110-15-0205(4)-(5): full days replace the school-year mix.
        partial_package = (
            family_home_rates.FULL_DAY * units.family_home_full_days
            if period.start.month in units.family_home_summer_months
            else family_home_rates.PARTIAL_DAY * units.family_home_partial_days
            + family_home_rates.FULL_DAY
            * units.family_home_full_days_in_partial_day_unit
        )
        family_home_monthly = select(
            [
                scheduled,
                (family_part_time & has_days) | few_days,
                is_full_time_partial_day & ~family_part_time,
            ],
            [
                schedule_amount(family_home_rates),
                family_home_rates[day_type] * days,
                partial_package,
            ],
            # WAC 110-15-0190(4)(a): 110 hours of care bring 22 full days, also
            # when each day is shorter than five hours.
            default=where(
                full_time_care,
                family_home_rates.FULL_DAY,
                family_home_rates[day_type],
            )
            * units.family_home_full_days,
        )

        authorized_hours = person("wa_wccc_authorized_hours", period)
        in_home_hours = where(
            is_full_day,
            units.in_home_relative_full_hours,
            units.in_home_relative_half_day_hours,
        )
        in_home_monthly = rates.in_home_relative * where(
            authorized_hours >= 0, authorized_hours, in_home_hours
        )

        provider_type = person("wa_wccc_provider_type", period)
        return select(
            [
                provider_type == WAWCCCProviderType.CENTER,
                provider_type == WAWCCCProviderType.FAMILY_HOME,
                provider_type == WAWCCCProviderType.IN_HOME_RELATIVE,
            ],
            [center_monthly, family_home_monthly, in_home_monthly],
        )

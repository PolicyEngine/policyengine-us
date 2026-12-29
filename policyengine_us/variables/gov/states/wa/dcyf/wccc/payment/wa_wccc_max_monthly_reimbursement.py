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
    label = "Washington WCCC monthly approved activity hours"
    documentation = (
        "For a working parent attending college part time, enter total monthly "
        "hours of work and approved study combined. Enter authorized child care "
        "units separately for the child. Leave blank or enter -1 to use work hours."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0190"


def has_part_time_activity(person, period, full_time_hours):
    """Whether a head or spouse on the child's return has too few activity hours.

    Two parents get care only while their activities overlap, so one parent
    with entered hours below the limit is enough. Hours that are blank or zero
    say nothing, and study, school and disability are other approved reasons.
    """
    year = period.this_year
    hours = person("weekly_hours_worked_before_lsr", year)
    other_activity = (
        person("is_full_time_student", year)
        | person("is_in_k12_school", year)
        | person("wa_wccc_high_school_parent", period)
        | person("is_disabled", year)
    )
    below_limit = hours * WEEKS_IN_YEAR < full_time_hours * MONTHS_IN_YEAR
    if (period.start.year, period.start.month) >= (2023, 7):
        approved = person("wa_wccc_approved_activity_hours", period)
        studying = person("is_part_time_college_student", year)
        below_limit = where(
            studying & (approved >= 0), approved < full_time_hours, below_limit
        )
    below = (
        person("is_tax_unit_head_or_spouse", year)
        & (hours > 0)
        & below_limit
        & ~other_activity
    )
    return person.tax_unit.any(below)


class wa_wccc_max_monthly_reimbursement(Variable):
    value_type = float
    entity = Person
    label = "Washington WCCC maximum monthly reimbursement per child"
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
        part_time = has_part_time_activity(
            person, period, units.full_time_activity_hours
        )
        days = person("childcare_attending_days_per_month", period.this_year)
        part_time_days = part_time & (days > 0)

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
                part_time_days,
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
                part_time_days,
                is_full_time_partial_day & ~part_time,
            ],
            [
                schedule_amount(family_home_rates),
                family_home_rates[day_type] * days,
                partial_package,
            ],
            default=family_home_rates[day_type] * units.family_home_full_days,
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

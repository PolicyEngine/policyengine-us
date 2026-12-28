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

        center_region = person.household("wa_wccc_center_region", period)
        center_age = person("wa_wccc_center_age_group", period)
        center_days = where(is_full_day, units.center_full_days, units.center_half_days)
        center_rates = rates.center[center_region][center_age]
        summer_center = (
            (period.start.month in units.summer_months)
            & is_full_day
            & (center_age == WAWCCCCenterAgeGroup.SCHOOL_AGE)
        )
        center_monthly = where(
            scheduled,
            schedule_amount(center_rates),
            where(
                summer_center,
                center_rates.HALF_DAY * units.center_summer_half_days,
                center_rates[day_type] * center_days,
            ),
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
        family_home_monthly = where(
            is_full_time_partial_day,
            partial_package,
            family_home_rates[day_type] * units.family_home_full_days,
        )

        family_home_monthly = where(
            scheduled, schedule_amount(family_home_rates), family_home_monthly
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

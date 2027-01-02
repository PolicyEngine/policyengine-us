from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_authorized_weekly_hours import (
    attendance_hours,
    input_rows,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_age_group import (
    NEChildCareSubsidyAgeGroup,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_quality_tier import (
    NEChildCareSubsidyQualityTier,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_rate_unit import (
    NEChildCareSubsidyRateUnit,
)


class ne_child_care_subsidy_maximum_provider_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy maximum monthly provider rate"
    defined_for = "ne_child_care_subsidy_provider_eligible"
    reference = (
        "https://dhhs.ne.gov/Child%20Care%20Documents/Subsidy-Rates.pdf",
        "https://dhhs.ne.gov/Documents/CC-Subsidy-Provider-Booklet.pdf#page=31",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=10",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        if not p.in_home_hourly_rate_in_effect:
            return person.filled_array(0)
        provider = person("ne_child_care_subsidy_provider_type", period)
        age_group = person("ne_child_care_subsidy_age_group", period)
        quality = person("ne_child_care_subsidy_quality_tier", period)
        rate_unit = person("ne_child_care_subsidy_rate_unit", period)
        location = person.household("ne_child_care_subsidy_location", period.this_year)

        # Survey households state no provider type. Price it as a center.
        center = (provider == NEChildCareSubsidyProviderType.CENTER) | (
            provider == NEChildCareSubsidyProviderType.NOT_STATED
        )
        provider_key = where(
            center,
            NEChildCareSubsidyProviderType.CENTER.name,
            NEChildCareSubsidyProviderType.HOME_I_II.name,
        )
        quality_key = select(
            [
                quality == NEChildCareSubsidyQualityTier.BASE,
                quality == NEChildCareSubsidyQualityTier.ACCREDITED_STEP_3,
                quality == NEChildCareSubsidyQualityTier.STEP_4,
                quality == NEChildCareSubsidyQualityTier.STEP_5,
                quality == NEChildCareSubsidyQualityTier.NONE,
            ],
            [
                NEChildCareSubsidyQualityTier.BASE.name,
                NEChildCareSubsidyQualityTier.ACCREDITED_STEP_3.name,
                NEChildCareSubsidyQualityTier.STEP_4.name,
                NEChildCareSubsidyQualityTier.STEP_5.name,
                NEChildCareSubsidyQualityTier.BASE.name,
            ],
            default=NEChildCareSubsidyQualityTier.BASE.name,
        )
        unit_key = select(
            [
                rate_unit == NEChildCareSubsidyRateUnit.PARTIAL_DAY,
                rate_unit == NEChildCareSubsidyRateUnit.FULL_DAY,
                rate_unit == NEChildCareSubsidyRateUnit.FULL_PLUS_PARTIAL,
                rate_unit == NEChildCareSubsidyRateUnit.HOUR,
                rate_unit == NEChildCareSubsidyRateUnit.NONE,
            ],
            [
                NEChildCareSubsidyRateUnit.PARTIAL_DAY.name,
                NEChildCareSubsidyRateUnit.FULL_DAY.name,
                NEChildCareSubsidyRateUnit.FULL_PLUS_PARTIAL.name,
                NEChildCareSubsidyRateUnit.PARTIAL_DAY.name,
                NEChildCareSubsidyRateUnit.PARTIAL_DAY.name,
            ],
            default=NEChildCareSubsidyRateUnit.PARTIAL_DAY.name,
        )
        # Daily rates start later. A zero maximum leaves the charge uncapped.
        licensed_daily = exempt_family_daily = 0
        if p.provider_rate_model_in_effect:
            licensed_daily = p.rates.licensed[location][provider_key][age_group][
                quality_key
            ][unit_key]
            exempt_family_daily = p.rates.license_exempt_family_home[location][unit_key]

        attending_days = max_(
            person("childcare_attending_days_per_month", period.this_year), 0
        )
        licensed_monthly = licensed_daily * attending_days
        exempt_family_monthly = exempt_family_daily * attending_days
        members = person.spm_unit.members
        member_provider = members("ne_child_care_subsidy_provider_type", period)
        member_provider_eligible = members(
            "ne_child_care_subsidy_provider_eligible", period
        )
        member_in_home = (
            member_provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME
        ) & member_provider_eligible
        authorization = "ne_child_care_subsidy_authorized_weekly_hours"
        member_hours = members(authorization, period)
        direct = input_rows(members, authorization, period, member_hours)
        if np.any(direct):
            # 392 NAC 3-004.01(A): pay reported attendance up to the
            # authorization. No separately billable absence is assumed.
            attendance, known = attendance_hours(members, period.this_year, p.activity)
            # A larger authorization can describe a combined shift unless
            # it exceeds even the sum of all reported attendance.
            shared = person.spm_unit.sum(member_in_home) > 1
            incomplete = person.spm_unit.any(member_in_home & ~known)
            total = person.spm_unit.sum(member_in_home * attendance)
            combined = shared & (incomplete | (member_hours <= total))
            capped = where(
                known & ~combined, min_(member_hours, attendance), member_hours
            )
            member_hours = where(direct, capped, attendance)
        # One provider serves the family. Overlap the children's whole days
        # as much as possible, keeping the longest shift on each day.
        limit = p.activity.max_weekly_hours
        daily = min_(
            members("childcare_hours_per_day", period.this_year),
            p.activity.max_daily_hours,
        )
        days = members("childcare_days_per_week", period.this_year)
        scheduled = min_(daily * days, limit)
        # A shorter weekly authorization does not prove the daily schedule.
        full_schedule = (
            member_in_home
            & (daily > 0)
            & (days > 0)
            & (np.round(member_hours, 2) >= np.round(scheduled, 2))
        )
        schedule_hours = 0
        for day in range(1, 8):
            schedule_hours += person.spm_unit.max(
                where(full_schedule & (days >= day), daily, 0)
            )

        longest = person.spm_unit.max(member_hours * member_in_home)
        hours = min_(limit, max_(longest, schedule_hours))
        overtime = max_(hours - p.overtime_threshold, 0)
        paid_hours = hours + overtime * (p.overtime_multiplier - 1)
        # Without reported hours the full charge counts until October 2025.
        # After that use 60 plain hours. Enter actual hours to claim overtime.
        fallback = limit if p.provider_rate_model_in_effect else 0
        in_home_hours = where(longest == 0, fallback, paid_hours)
        in_home_monthly = (
            p.rates.license_exempt_in_home
            * in_home_hours
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
        in_home_child_count = person.spm_unit.sum(member_in_home)
        in_home_base_per_child = where(
            in_home_child_count > 0,
            in_home_monthly / max_(in_home_child_count, 1),
            0,
        )
        base_rate = select(
            [
                provider == NEChildCareSubsidyProviderType.HOME_I_II,
                center,
                provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_FAMILY_HOME,
                provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME,
                provider == NEChildCareSubsidyProviderType.NONE,
            ],
            [
                licensed_monthly,
                licensed_monthly,
                exempt_family_monthly,
                in_home_base_per_child,
                0,
            ],
            default=0,
        )

        special_needs = person("ne_dhhs_has_special_needs", period.this_year)
        special_increase = where(
            provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME,
            in_home_monthly * p.special_needs.in_home_increase_per_child,
            base_rate * p.special_needs.max_increase,
        )
        special_increase = where(special_needs, special_increase, 0)
        # Section 68-1206(3) makes tiered rates an optional increase, so a
        # licensed provider with no reported quality rating receives the
        # chart's base rate (quality_key already maps NONE to BASE).
        return base_rate + special_increase

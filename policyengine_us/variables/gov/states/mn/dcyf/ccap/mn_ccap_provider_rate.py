from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_provider_type import (
    MNCCAPProviderType,
)
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_rate_unit import (
    MNCCAPRateUnit,
)


class mn_ccap_provider_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Minnesota CCAP maximum monthly provider rate per child"
    definition_period = MONTH
    defined_for = "mn_ccap_eligible_child"
    reference = (
        # DHS-6441E standard maximum rates, PDF pages 2-31.
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6441E-ENG#page=2",
        # DHS-6441F standard maximum rates, PDF pages 5-34.
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6441F-ENG#page=5",
        # Minn. Stat. 142E.17 subd. 1(f), 2(b) — daily and weekly payment caps.
        "https://www.revisor.mn.gov/statutes/cite/142E.17",
    )

    def formula(person, period, parameters):
        return monthly_provider_rate(person, period, parameters, differential=0)


def monthly_provider_rate(person, period, parameters, differential):
    # Attendance is represented by aggregate hours and days, not dated service
    # periods. Use the rates in effect at the start of the model month;
    # the January 6, 2025 update is first reflected in February.
    p = parameters(period).gov.states.mn.dcyf.ccap.rates
    provider_type = person("mn_ccap_provider_type", period)
    age_group = person("mn_ccap_age_group", period)
    rate_unit = person("mn_ccap_rate_unit", period)
    # defined_for filters output but does not short-circuit vectorized
    # execution, so mask on Minnesota before indexing county_str; non-MN
    # county strings are absent from the rate tables and would crash the
    # lookup.
    county = person.household("county_str", period.this_year)
    in_mn = person.household("state_code_str", period.this_year) == "MN"
    county_key = where(in_mn, county, "HENNEPIN_COUNTY_MN")

    # Centers and license-exempt programs (paid at the center rate per
    # section 9.9) use the child care center column; family child care
    # providers use the family child care column. Legal non-licensed
    # providers use their own hourly rate table.
    family = MNCCAPProviderType.FAMILY_CHILD_CARE.name
    center = MNCCAPProviderType.CHILD_CARE_CENTER.name
    uses_center = (provider_type == MNCCAPProviderType.CHILD_CARE_CENTER) | (
        provider_type == MNCCAPProviderType.LICENSE_EXEMPT
    )

    weekly_rate = where(
        uses_center,
        p.weekly[center][age_group][county_key],
        p.weekly[family][age_group][county_key],
    )
    full_day_rate = where(
        uses_center,
        p.full_day[center][age_group][county_key],
        p.full_day[family][age_group][county_key],
    )
    hourly_rate = where(
        uses_center,
        p.hourly[center][age_group][county_key],
        p.hourly[family][age_group][county_key],
    )
    lnl_hourly_rate = p.lnl_hourly[age_group][county_key]

    # DHS-6442E and DHS-6824C publish adjusted unit rates in cents. Round
    # the increase half up before applying attendance and payment caps.
    def adjusted_rate(rate):
        cents = np.rint(rate * 100)
        return (cents + np.floor(cents * differential + 0.5)) / 100

    weekly_rate = adjusted_rate(weekly_rate)
    full_day_rate = adjusted_rate(full_day_rate)
    hourly_rate = adjusted_rate(hourly_rate)
    lnl_hourly_rate = adjusted_rate(lnl_hourly_rate)

    year = period.this_year
    total_day = person("childcare_hours_per_day", year)
    total_week = person("childcare_hours_per_week", year)
    days_per_month = person("childcare_attending_days_per_month", year)
    infer_days = days_per_month == 0
    if parameters(
        period
    ).gov.states.mn.dcyf.ccap.certification_and_weekly_rules_in_effect:
        hours_per_day = max_(person("mn_ccap_provider_hours_per_day", period), 0)
        hours_per_week = max_(person("mn_ccap_provider_hours_per_week", period), 0)
        # Core fills the rest of an input array with zeros. Only an entry
        # for this child overrides the child's own monthly attendance.
        name = "mn_ccap_provider_attending_days_per_month"
        entered = reported(person, name, period)
        days_per_month = where(entered, max_(person(name, period), 0), days_per_month)
        infer_days &= ~entered
    else:
        hours_per_day = total_day
        hours_per_week = total_week
    weeks_per_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR

    # Section 9.9: use total weekly days only for the whole schedule.
    weekly_days = person("childcare_days_per_week", year)
    same_schedule = (hours_per_week == total_week) & (hours_per_day == total_day)
    positive_hours = (hours_per_week > 0) & (hours_per_day > 0)
    estimated_days = where(
        same_schedule & (weekly_days > 0),
        weekly_days,
        hours_per_week / where(positive_hours, hours_per_day, 1),
    )
    days_per_month = where(
        infer_days & positive_hours, estimated_days * weeks_per_month, days_per_month
    )

    # Minn. Stat. 142E.17 subd. 1(f): payment for one day of care cannot
    # exceed the daily rate and payment for one week cannot exceed the
    # weekly rate. Cap the hourly rate at the daily rate per day, then cap
    # the week at the weekly rate.
    capped_daily = min_(hourly_rate * hours_per_day, full_day_rate)
    effective_hourly = where(
        hours_per_day > 0, capped_daily / hours_per_day, hourly_rate
    )
    weekly_from_hourly = min_(effective_hourly * hours_per_week, weekly_rate)
    monthly_hourly = weekly_from_hourly * weeks_per_month

    # A week of full-day care cannot exceed the weekly rate.
    monthly_full_day = min_(
        full_day_rate * days_per_month, weekly_rate * weeks_per_month
    )
    monthly_weekly = weekly_rate * weeks_per_month

    # Subd. 2(b): legal non-licensed providers are paid hourly, capped at
    # the maximum payable hours per day and per week.
    lnl_daily_fraction = where(
        hours_per_day > p.lnl_max_daily_hours,
        p.lnl_max_daily_hours / hours_per_day,
        1,
    )
    lnl_weekly_hours = min_(hours_per_week * lnl_daily_fraction, p.lnl_max_weekly_hours)
    monthly_lnl = lnl_hourly_rate * lnl_weekly_hours * weeks_per_month

    return select(
        [
            rate_unit == MNCCAPRateUnit.WEEKLY,
            rate_unit == MNCCAPRateUnit.FULL_DAY,
            rate_unit == MNCCAPRateUnit.LNL_HOURLY,
        ],
        [
            monthly_weekly,
            monthly_full_day,
            monthly_lnl,
        ],
        default=monthly_hourly,
    )

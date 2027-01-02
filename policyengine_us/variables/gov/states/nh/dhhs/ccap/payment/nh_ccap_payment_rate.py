from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_child_age_category import (
    NHCCAPChildAgeCategory,
    _age_category_index,
    _age_in_months,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_provider_type import (
    NHCCAPProviderType,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_service_level import (
    NHCCAPServiceLevel,
    _level_at_age,
)


def _supplied(person, variable, period):
    holder = person.get_holder(variable)
    return period in holder.get_input_periods(branch_name=person.simulation.branch_name)


def _opening_age_category(person, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.age_category
    category = person("nh_ccap_child_age_category", period)
    if (
        not p.use_current_age
        or not _supplied(person, "monthly_age", period)
        or _supplied(person, "nh_ccap_child_age_category", period)
    ):
        return category

    # Only an age entered for this month dates a birthday. An annual
    # fallback, even after a dated observation last month, does not.
    entered = person("medicaid_ltss_monthly_age_explicit_marker", period)
    age_months = _age_in_months(person, period, parameters)
    previous_month = period.last_month
    # He-C 6910.17(i): only birthdays before the latest Monday change the
    # opening rate. Estimate elapsed days from the fractional month and round
    # to the nearest day when finding the age on the preceding Sunday.
    days_since_sunday = period.start.date.weekday() + 1
    age_on_sunday = age_months - (days_since_sunday - 0.5) / previous_month.size_in_days
    opening_category = _age_category_index(age_on_sunday, p)
    return NHCCAPChildAgeCategory.encode(where(entered, opening_category, category))


class nh_ccap_payment_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "New Hampshire Child Care Scholarship Program weekly payment rate"
    definition_period = MONTH
    defined_for = "nh_ccap_eligible_child"
    reference = (
        "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://www.dhhs.nh.gov/sites/g/files/ehbemt476/files/documents2/bcdhsc-form-2533.pdf#page=1",
    )

    def formula(person, period, parameters):
        category = _opening_age_category(person, period, parameters)
        service_level = person("nh_ccap_service_level", period)
        return _rate_for_category(person, period, parameters, category, service_level)


def _rate_for_category(person, period, parameters, age_category, service_level):
    p = parameters(period).gov.states.nh.dhhs.ccap.payment
    provider_type = person("nh_ccap_provider_type", period)

    licensed_center_rate = p.rates.licensed_center[age_category][service_level]
    licensed_family_rate = p.rates.licensed_family[age_category][service_level]
    exempt_in_home_rate = licensed_family_rate * p.exempt_in_home_rate
    # Form 2533: exempt center uses school-age center rate as base
    school_age_center_rate = p.rates.licensed_center.SCHOOL_AGE[service_level]
    exempt_center_rate = where(
        person("nh_ccap_underage_for_exempt_center", period),
        0,
        school_age_center_rate * p.exempt_center_rate,
    )

    return select(
        [
            provider_type == NHCCAPProviderType.LICENSED_CENTER,
            provider_type == NHCCAPProviderType.LICENSED_FAMILY,
            provider_type == NHCCAPProviderType.LICENSE_EXEMPT_IN_HOME,
        ],
        [
            licensed_center_rate,
            licensed_family_rate,
            exempt_in_home_rate,
        ],
        default=exempt_center_rate,
    )


def _later_rate(person, period, parameters):
    # He-C 6910.17(i). A supplied weekly rate or category applies throughout
    # its input month. Annual age alone cannot locate a change within a month.
    p = parameters(period).gov.states.nh.dhhs.ccap.age_category
    if (
        not p.use_current_age
        or not _supplied(person, "monthly_age", period)
        or _supplied(person, "nh_ccap_payment_rate", period)
        or _supplied(person, "nh_ccap_child_age_category", period)
    ):
        return None
    entered = person("medicaid_ltss_monthly_age_explicit_marker", period)
    if not entered.any():
        return None

    # The bands are more than a month apart. Only the next boundary after
    # the opening category can affect this month, including a pending Monday
    # after a birthday late last month.
    opening = _opening_age_category(person, period, parameters)
    boundary = select(
        [
            opening == NHCCAPChildAgeCategory.INFANT,
            opening == NHCCAPChildAgeCategory.TODDLER,
        ],
        [p.infant_max_months, p.toddler_max_months],
        default=p.preschool_max_months,
    )
    months = boundary - _age_in_months(person, period, parameters)
    days = period.size_in_days
    month_length = where(months < 0, period.last_month.size_in_days, days)
    birthday = np.rint(months * month_length)
    # Offset zero is the first day. A Monday birthday waits a full week.
    weekday = period.start.date.weekday()
    monday = birthday + 7 - (weekday + birthday) % 7
    changes = (
        entered
        & (opening != NHCCAPChildAgeCategory.SCHOOL_AGE)
        & (monday > 0)
        & (monday < days)
    )
    if not changes.any():
        return None
    category = NHCCAPChildAgeCategory.encode(_age_category_index(boundary, p))
    # A child who reaches 79 months in summer vacation also returns to
    # full-time service. A supplied service level applies throughout the month.
    service_level = person("nh_ccap_service_level", period)
    if not _supplied(person, "nh_ccap_service_level", period):
        service_level = NHCCAPServiceLevel.encode(
            _level_at_age(person, period, parameters, boundary)
        )
    rate = _rate_for_category(person, period, parameters, category, service_level)
    return rate, where(changes, (days - monday) / days, 0)

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_child_age_category import (
    NHCCAPChildAgeCategory,
    _age_category_index,
    _age_in_months,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_provider_type import (
    NHCCAPProviderType,
)


def _opening_age_category(person, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.age_category
    category = person("nh_ccap_child_age_category", period)
    age_months = _age_in_months(person, period, parameters)
    previous_month = period.last_month
    previous_age = person("monthly_age", previous_month)
    annual_age = person("age", period.this_year)
    previous_annual_age = person("age", previous_month.this_year)
    # An annual age carried into a month does not date an age-category change.
    has_monthly_age = (age_months != annual_age * MONTHS_IN_YEAR) | (
        (previous_age != previous_annual_age)
        & (previous_age * MONTHS_IN_YEAR < age_months)
    )

    # He-C 6910.17(i): only birthdays before the latest Monday change the
    # opening rate. Estimate elapsed days from the fractional month and round
    # to the nearest day when finding the age on the preceding Sunday.
    days_since_sunday = period.start.date.weekday() + 1
    age_on_sunday = age_months - (days_since_sunday - 0.5) / previous_month.size_in_days
    current_category = _age_category_index(age_months, p)
    opening_category = _age_category_index(age_on_sunday, p)
    return NHCCAPChildAgeCategory.encode(
        where(
            p.use_current_age & has_monthly_age & (category == current_category),
            opening_category,
            category,
        )
    )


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
        p = parameters(period).gov.states.nh.dhhs.ccap.payment
        provider_type = person("nh_ccap_provider_type", period)
        age_category = _opening_age_category(person, period, parameters)
        service_level = person("nh_ccap_service_level", period)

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

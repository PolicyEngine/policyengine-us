from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_outside_family import (
    monthly_status,
)


class me_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Maine CCAP"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=5",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=11",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=12",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dhhs.ccap.age_limit
        age = person("age_in_month", period)
        is_disabled = person("is_disabled", period.this_year)
        # Section 2.A.7.c: a Child with Special Needs or a child under court
        # supervision (Definition 19(f)) shares the special-needs age limit.
        court_supervision = person("is_under_court_supervision", period.this_year)
        age_limit = where(is_disabled | court_supervision, p.special_needs, p.child)
        age_eligible = age < age_limit
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        outside = monthly_status(person, period, "me_ccap_outside_family")
        return age_eligible & is_dependent & immigration_eligible & ~outside

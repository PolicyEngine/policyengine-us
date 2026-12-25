from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    lives_with_parent_or_relative,
    outside_minor_parent_application,
    receives_ssi,
    under_age_limit,
)


class ar_tea_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas TEA qualifying child"
    documentation = (
        "A citizen or qualified noncitizen under 18 who lives with a parent or "
        "caretaker relative and receives no SSI. In a family that already gets "
        "TEA, a child still counts in the month of the 18th birthday."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR §§ 502-403 and 502-404, PDF pages 61-63.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=61",
        # 20 CAR § 502-909(a).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=156",
        # Manual §§ 2210 and 2211, PDF pages 43-44.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=43",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.eligibility
        turns_age_limit = (
            person.spm_unit("is_tanf_enrolled", period)
            & (person("age_in_month", period) >= p.child_age_limit)
            & under_age_limit(person, period.last_month, p.child_age_limit)
        )
        age_eligible = (
            under_age_limit(person, period, p.child_age_limit) | turns_age_limit
        )
        return (
            age_eligible
            & lives_with_parent_or_relative(person, period, p.child_age_limit)
            & person("ar_tea_immigration_status_eligible", period.this_year)
            & ~receives_ssi(person, period)
            & ~outside_minor_parent_application(person, period)
        )

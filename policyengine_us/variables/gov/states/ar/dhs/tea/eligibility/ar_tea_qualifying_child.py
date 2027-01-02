from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    lives_with_parent_or_relative,
    meets_status_test,
    of_child_age,
    outside_minor_parent_application,
    receives_ssi,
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
        return (
            of_child_age(person, period, p)
            & lives_with_parent_or_relative(person, period, p)
            & meets_status_test(person, period)
            & ~receives_ssi(person, period)
            & ~outside_minor_parent_application(person, period)
        )

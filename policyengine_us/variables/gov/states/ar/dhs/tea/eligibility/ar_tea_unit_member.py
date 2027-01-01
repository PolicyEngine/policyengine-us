from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    caretaker_relative,
    excluded_for_long_custody,
    meets_status_test,
    outside_minor_parent_application,
    parent_or_stepparent,
    receives_ssi,
)


class ar_tea_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Arkansas TEA assistance unit"
    documentation = (
        "Qualifying children, their parents and stepparents, and one caretaker "
        "relative of children whose parents live elsewhere. The caretaker is "
        "taken to join unless ar_tea_caretaker_relative_joins is false. SSI "
        "recipients, people without a qualifying immigration status and people "
        "outside an application for a minor parent and her child stay out. "
        "Parents in jail for more than 45 days stay out when two consecutive "
        "full months show the absence, another caretaker remains at home "
        "and no other TEA family shares the unit. A family on TEA keeps the "
        "grant for the month in which they leave. For January, the calculation "
        "needs is_incarcerated for the preceding December to establish departure. "
        "Without a qualifying child there is no grant. Then this marks every "
        "adult without SSI, whatever their status, for the amounts shown."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-402, PDF pages 58-61.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58",
        # Manual § 2201.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=40",
        # 20 CAR § 502-403(c)(4)(A).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=62",
        # Manual § 2210.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=43",
        # 20 CAR § 502-909(a)(2).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=156",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea
        age_limit = p.eligibility.child_age_limit
        ssi = p.payment_standard.excludes_ssi_recipients & receives_ssi(person, period)
        can_join = (
            ~ssi
            & meets_status_test(person, period)
            & ~excluded_for_long_custody(person, period, p.eligibility)
        )
        child = person("ar_tea_qualifying_child", period)
        adult_member = can_join & (
            parent_or_stepparent(person, period, p.eligibility)
            | (
                person.spm_unit("ar_tea_caretaker_relative_joins", period)
                & caretaker_relative(person, period, age_limit, can_join)
            )
        )
        # Without a qualifying child nobody is eligible, so this only sets the
        # amounts shown for a household that fails.
        no_child = ~person.spm_unit.any(child)
        other_adult = no_child & ~ssi & (person("age_in_month", period) >= age_limit)
        # 20 CAR § 502-402(f)(1): an application for a minor parent and her
        # child only leaves out her own parents.
        outside = outside_minor_parent_application(person, period)
        return (child | adult_member | other_adult) & ~outside

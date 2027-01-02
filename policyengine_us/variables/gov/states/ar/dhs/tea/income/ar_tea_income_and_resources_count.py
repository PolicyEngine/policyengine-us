from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    excluded_for_long_custody,
    outside_minor_parent_application,
    parent_or_stepparent,
    receives_ssi,
)


class ar_tea_income_and_resources_count(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas TEA counts this person's income and resources"
    documentation = (
        "Members of the assistance unit, and parents and stepparents who live "
        "with the child but are outside the unit, unless they receive SSI."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-502, PDF pages 103-104.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=103",
        # Manual § 2310.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=74",
        # Manual § 2270, PDF pages 57-58.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=57",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea
        ssi = p.payment_standard.excludes_ssi_recipients & receives_ssi(person, period)
        resident_parent = parent_or_stepparent(
            person, period, p.eligibility
        ) & ~excluded_for_long_custody(person, period, p.eligibility)
        # 20 CAR § 502-510(a)(6): the income of a minor parent's own parents
        # doesn't count when they are left out of the application.
        outside = outside_minor_parent_application(person, period)
        return person("ar_tea_unit_member", period) | (
            resident_parent & ~ssi & ~outside
        )

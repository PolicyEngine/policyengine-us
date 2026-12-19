from policyengine_us.model_api import *


class basic_health_program_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Basic Health Program enrolled"
    definition_period = YEAR
    reference = (
        "https://www.medicaid.gov/basic-health-program",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
    )
    defined_for = "is_basic_health_program_eligible"

    def formula(person, period, parameters):
        takes_up = person("takes_up_basic_health_program_if_eligible", period)
        # A person whose Marketplace coverage got advance premium tax credit
        # payments was found not eligible for a Basic Health Program by the
        # Exchange (45 CFR 155.305(f)(1)(ii)(B)) and is enrolled in that
        # plan instead.
        marketplace_with_advance_payments = person(
            "aca_advance_ptc_paid_on_eligible_estimate", period
        )
        return takes_up & ~marketplace_with_advance_payments

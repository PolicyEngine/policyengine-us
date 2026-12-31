from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def modeled_enrollment(person, period):
    takes_up = person("takes_up_chip_if_eligible", period)
    # A person whose Marketplace coverage got advance premium tax credit
    # payments was found not eligible for CHIP by the Exchange (45 CFR
    # 155.305(f)(1)(ii)(B)) and is enrolled in that plan instead.
    marketplace_with_advance_payments = person(
        "aca_advance_ptc_paid_on_eligible_estimate", period
    )
    return takes_up & ~marketplace_with_advance_payments


def enrolled_in_chip(person, year):
    """Who is enrolled, also beside people whose enrollment was entered.

    Core fills the blanks with false once anybody enters chip_enrolled. Those people
    keep the answer that the model works out.
    """
    enrolled = person("chip_enrolled", year)
    if not has_input_for_period(person.simulation, "chip_enrolled", year):
        return enrolled
    modeled = person("is_chip_eligible", year) & modeled_enrollment(person, year)
    return where(reported(person, "chip_enrolled", year), enrolled, modeled)


class chip_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "CHIP enrolled"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/chapter-7/subchapter-XXI",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
    )
    defined_for = "is_chip_eligible"

    def formula(person, period, parameters):
        return modeled_enrollment(person, period)

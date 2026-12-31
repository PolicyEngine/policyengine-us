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


def _entered(person, name, year):
    """An array supplied after the household was built answers for everyone."""
    writes = getattr(person.simulation.get_holder(name), "_ltss_set_inputs", None) or ()
    return reported(person, name, year) | any(when == year for _, when in writes)


def enrolled_in_chip(person, year):
    """Who is enrolled, also beside people whose enrollment was entered.

    Core fills blanks with false when anyone enters chip_enrolled or
    is_chip_eligible. Keep the modeled answer for each missing entry.
    """
    enrolled = person("chip_enrolled", year)
    names = ("chip_enrolled", "is_chip_eligible")
    if not any(has_input_for_period(person.simulation, name, year) for name in names):
        return enrolled
    entered = _entered(person, "chip_enrolled", year)
    if entered.all():
        return enrolled
    category = person("chip_category", year)
    eligible = where(
        _entered(person, "is_chip_eligible", year),
        person("is_chip_eligible", year),
        category != category.possible_values.NONE,
    )
    modeled = eligible & modeled_enrollment(person, year)
    return where(entered, enrolled, modeled)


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

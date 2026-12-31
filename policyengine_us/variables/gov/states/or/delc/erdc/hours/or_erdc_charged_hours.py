from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from importlib import import_module

MISSING_HOURS = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.hours.or_erdc_monthly_billed_hours"
).MISSING_HOURS


def monthly_bill(person, period, name, missing):
    # PolicyEngine/policyengine-core#810: an input can carry into later
    # months, and one child's monthly input can hide another's annual input.
    # Read only exact periods, choosing month, year, then fallback per child.
    fallback = np.full(person.count, missing, dtype=float)
    year = period.this_year
    if has_input_for_period(person.simulation, name, year):
        fallback = person(name, year)
    if has_input_for_period(person.simulation, name, period):
        monthly = person(name, period)
        return where(monthly == missing, fallback, monthly)
    return fallback


class or_erdc_charged_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    label = "Oregon ERDC hours of care the provider charges for"
    documentation = (
        "The hours billed for the month, rounded up to whole hours. Without a "
        "bill, the authorized hours."
    )
    defined_for = "or_erdc_eligible_child"
    reference = "https://www.oregon.gov/delc/providers/CCLD_Library/CCLD-1039-ERDC-Provider-Guide-EN.pdf#page=35"

    def formula(person, period, parameters):
        hours = monthly_bill(
            person, period, "or_erdc_monthly_billed_hours", MISSING_HOURS
        )
        return where(
            hours == MISSING_HOURS,
            person("or_erdc_monthly_care_hours", period),
            np.ceil(max_(hours, 0)),
        )

from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)


def unemployment_pay(person, period):
    """The month's own pay for a person with an entry for all twelve months.

    For everybody else a twelfth of the year's pay counts, as in TANF.
    """
    name = "monthly_unemployment_compensation"
    entered = entered_pay(person, period.this_year, name)
    average = person("total_unemployment_compensation", period)
    return where(entered, person(name, period), average)


class dc_power_unemployment_received(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives unemployment compensation in the DC POWER benefit month"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)"
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        return unemployment_pay(person, period) > 0

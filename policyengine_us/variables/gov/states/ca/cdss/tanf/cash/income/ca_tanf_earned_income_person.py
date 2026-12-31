from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def earned_from_sources(person, period, parameters):
    p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
    # Per MPP 44-133.21, the income of an SSI/SSP recipient, who is
    # excluded from the AU (MPP 82-832.1(d)), is not counted.
    is_member = person("ca_tanf_is_assistance_unit_member", period.this_year)
    return add(person, period, p.earned) * is_member


def earned_in_month(person, month, parameters):
    """Each person's earnings in the month, entered or worked out.

    Once one person enters an amount for a month, Core stores zero for
    everybody without an entry, also in other homes.
    """
    name = "ca_tanf_earned_income_person"
    earned = person(name, month)
    if not has_input_for_period(person.simulation, name, month):
        return earned
    worked_out = earned_from_sources(person, month, parameters)
    return where(reported(person, name, month), earned, worked_out)


class ca_tanf_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "California CalWORKs gross earned income per person"
    unit = USD
    defined_for = StateCode.CA
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        return earned_from_sources(person, period, parameters)

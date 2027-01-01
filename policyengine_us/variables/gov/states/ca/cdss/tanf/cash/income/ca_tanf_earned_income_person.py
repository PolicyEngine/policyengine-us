from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._income_counts import (
    is_aided_relative,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def earned_in_month(person, month, parameters):
    """The earnings that count in the month, entered or worked out.

    An entry counts only for a member of the unit (MPP 44-133.1). Once one person
    enters a month, Core stores zero for everybody else. Work out the pay of the
    one relative in the children's unit, which decided that the relative is in it.
    """
    name = "ca_tanf_earned_income_person"
    earned = person(name, month)
    if not has_input_for_period(person.simulation, name, month):
        return earned
    year = month.this_year
    child = parent_roles(person, year, parameters)[0]
    hidden = is_aided_relative(person, year, child) & ~reported(person, name, month)
    p = parameters(month).gov.states.ca.cdss.tanf.cash.income.sources
    earned = where(hidden, add(person, month, p.earned), earned)
    return earned * person("ca_tanf_is_assistance_unit_member", year)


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
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
        # Per MPP 44-133.21, the income of an SSI/SSP recipient, who is
        # excluded from the AU (MPP 82-832.1(d)), is not counted.
        is_member = person("ca_tanf_is_assistance_unit_member", period.this_year)
        return add(person, period, p.earned) * is_member

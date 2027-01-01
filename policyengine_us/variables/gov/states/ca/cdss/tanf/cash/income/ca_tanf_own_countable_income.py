from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income.ca_tanf_farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class ca_tanf_own_countable_income(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs countable income of one person"
    documentation = (
        "What a person's own income would take off a CalWORKs grant, whether or "
        "not the person is in the assistance unit. It decides whether a relative "
        "who raises the children joins them."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=19",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/earned-income-disregards.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income
        # The program's own rent and farm variables already leave out people
        # outside the unit, so take the entries behind them.
        pay = [name for name in p.sources.earned if not name.startswith("ca_tanf_")]
        earned = add(person, period, pay) + farm_and_partnership_profit(person, period)
        for rent in ("rental_income", "farm_rent_income"):
            earned = earned + max_(person(rent, period), 0)
        disability = add(person, period, p.sources.db_unearned)
        other = add(person, period, [*p.sources.other_unearned, *p.sources.pension])
        flat = p.disregards.recipient.flat * MONTHS_IN_YEAR
        taxed = max_(earned - max_(flat - disability, 0), 0)
        countable = taxed * (1 - p.disregards.recipient.percentage)
        return countable + max_(disability - flat, 0) + other

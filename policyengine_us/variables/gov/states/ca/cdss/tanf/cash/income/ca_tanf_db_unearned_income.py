from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._countable import (
    income_share,
)


class ca_tanf_db_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Disability-Based Unearned Income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
        person = spm_unit.members
        income = add(person, period, p.db_unearned)
        return spm_unit.sum(income * income_share(person, period))

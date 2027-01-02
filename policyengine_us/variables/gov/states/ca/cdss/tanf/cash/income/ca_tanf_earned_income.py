from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income.ca_tanf_earned_income_person import (
    earned_in_month,
)


class ca_tanf_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs gross earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        months = period.get_subperiods(MONTH)
        earned = [earned_in_month(person, month, parameters) for month in months]
        return spm_unit.sum(np.sum(earned, axis=0))

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._countable import (
    income_share,
)


class ca_tanf_other_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs other unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    # PDF pages 11-12,17,39,48
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
        person = spm_unit.members
        share = income_share(person, period)
        income = add(person, period, p.other_unearned)
        # MPP 44-113.32. Avoid charging a nonmember relative's pension
        # when the model includes an extra adult (MPP 82-820.3).
        pension = add(person, period, p.pension)
        other_adult = spm_unit("ca_tanf_has_other_adult", period)
        return spm_unit.sum(income * share) + where(
            other_adult, 0, spm_unit.sum(pension * share)
        )

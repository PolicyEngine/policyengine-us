from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.atap.income.unearned.ak_atap_countable_unearned_income import (
    parents_payments,
)


class ak_atap_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska ATAP gross income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.470&secEnd=7.45.470"
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        outside = person("ak_atap_outside_grown_child", period)
        pupil = person("ak_atap_pupil_earnings_disregarded", period)
        earned = person("tanf_gross_earned_income", period)
        unearned = person("tanf_gross_unearned_income", period)
        return (
            spm_unit.sum(where(outside | pupil, 0, earned))
            + spm_unit.sum(where(outside, 0, unearned))
            + spm_unit.sum(parents_payments(person, period, parameters))
        )

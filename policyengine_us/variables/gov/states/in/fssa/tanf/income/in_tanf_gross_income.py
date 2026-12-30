from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class in_tanf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana TANF gross income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-1-1.7",
        # PDF pages 6, 11
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=6",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        participating = person("in_tanf_is_participating_member", period)
        profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
        earned = person("tanf_gross_earned_income", period) + profit
        return spm_unit.sum(where(participating, earned, 0)) + spm_unit(
            "in_tanf_unearned_income", period
        )

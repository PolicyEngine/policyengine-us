from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class me_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF gross earned income"
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. III, Section B(1)(a), and Ch. IV, Section D(2)
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=6",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=108",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        # "net profit from activities in which the individual is engaged as
        # self-employment"
        profit = farm_and_partnership_profit(person, period.this_year)
        return person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class ny_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New York TANF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.17",
    )

    def formula(person, period, parameters):
        exempt = person("ny_tanf_earned_income_exempt", period)
        # 18 NYCRR 352.17(a): profit from "a business enterprise or farming".
        profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
        earned = person("tanf_gross_earned_income", period) + profit
        return where(exempt, 0, earned)

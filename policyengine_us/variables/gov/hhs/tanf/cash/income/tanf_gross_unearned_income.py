from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income.tanf_counts_pay_by_month import (
    income_with_pay_by_month,
)


class tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Temporary Assistance for Needy Families (TANF) gross unearned income"
    unit = USD
    definition_period = MONTH

    def formula(person, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        return income_with_pay_by_month(
            person,
            period,
            parameters,
            sources,
            "total_unemployment_compensation",
            "monthly_unemployment_compensation",
        )

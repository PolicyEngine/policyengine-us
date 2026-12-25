"""Change SSI's period and quantity type for abolition switch tests."""

from policyengine_core.periods import MONTH
from policyengine_core.reforms import Reform
from policyengine_core.variables import QuantityType, Variable


class RestoreMonthlyIncomeInMarch(Reform):
    def apply(self):
        class ssi_unearned_income(Variable):
            definition_period = MONTH
            adds = ("taxable_private_pension_income", "dividend_income")

        self.update_variable(ssi_unearned_income)
        self.parameters.gov.abolitions.ssi_unearned_income.update(
            period="month:2026-01:2", value=True
        )


class AbolishDecemberStock(Reform):
    def apply(self):
        class ssi_unearned_income(Variable):
            definition_period = MONTH
            quantity_type = QuantityType.STOCK
            adds = ("taxable_private_pension_income",)

        self.update_variable(ssi_unearned_income)
        self.parameters.gov.abolitions.ssi_unearned_income.update(
            period="2026-12", value=True
        )

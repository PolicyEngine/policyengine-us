"""Reform for the LTSS annual income source tests."""

from policyengine_core.periods import MONTH
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable


class MonthlyIncomeSources(Reform):
    def apply(self):
        # Keep the baseline components so only the parent amounts switch off.
        class employment_income(Variable):
            definition_period = MONTH

        class pension_income(Variable):
            definition_period = MONTH

        self.update_variable(employment_income)
        self.update_variable(pension_income)
        switches = self.parameters.gov.abolitions
        switches.employment_income.update(start="2026-07-01", value=True)
        switches.pension_income.update(start="2026-07-01", value=True)

"""Dated switches for annual inputs and monthly LTSS amounts."""

from policyengine_core.parameters import Parameter
from policyengine_core.periods import MONTH, YEAR
from policyengine_core.reforms import Reform
from policyengine_core.variables import QuantityType, Variable


class MidyearSwitches(Reform):
    def apply(self):
        class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
            Variable
        ):
            definition_period = YEAR
            quantity_type = QuantityType.STOCK

        class medicaid_ltss_long_term_care_insurance_income(Variable):
            definition_period = YEAR

        # The annual SSI list includes strike benefits. This reform makes
        # them a monthly stock with both countable and excluded components.
        class strike_benefits(Variable):
            definition_period = MONTH
            quantity_type = QuantityType.STOCK
            adds = ("alimony_income", "dividend_income")

        self.update_variable(strike_benefits)
        self.update_variable(
            medicaid_ltss_couple_countable_resources_at_first_institutionalization
        )
        self.update_variable(medicaid_ltss_long_term_care_insurance_income)
        switches = self.parameters.gov.abolitions
        for name, month in (
            ("strike_benefits", "2026-12"),
            ("ssi_countable_income", "2026-07"),
            ("dividend_income", "2026-07"),
            (
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                "2026-07",
            ),
            ("medicaid_ltss_long_term_care_insurance_income", "2026-07"),
            ("medicaid_ltss_gross_earned_income", "2026-01"),
        ):
            if name not in switches.children:
                switches.add_child(
                    name,
                    Parameter(
                        f"gov.abolitions.{name}", data={"values": {"0000-01-01": False}}
                    ),
                )
            switches.children[name].update(period=month, value=True)
        switches.is_child_of_medicaid_caretaker.update(start="2026-08-01", value=True)

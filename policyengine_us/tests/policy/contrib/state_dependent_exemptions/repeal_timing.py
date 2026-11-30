from policyengine_core.reforms import Reform
from policyengine_us.reforms import create_structural_reforms_from_parameters


class Starts2026(Reform):
    def apply(self):
        self.parameters.gov.contrib.repeal_state_dependent_exemptions.in_effect.update(
            start="2026-01-01", value=True
        )
        create_structural_reforms_from_parameters(self.parameters, "2025").apply(self)


class RepealNowMassachusettsLater(Reform):
    def apply(self):
        self.parameters.gov.contrib.repeal_state_dependent_exemptions.in_effect.update(
            start="2025-01-01", value=True
        )
        ma = self.parameters.gov.contrib.states.ma.dependent_exemption
        ma.in_effect.update(start="2026-01-01", value=True)
        ma.amount.update(start="2026-01-01", value=2_000)
        create_structural_reforms_from_parameters(self.parameters, "2025").apply(self)

from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.enrolls_in_aca_marketplace import (
    has_federal_aca_ptc_subsidy,
    has_state_marketplace_subsidy,
)


class has_marketplace_premium_subsidy(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit gets a premium tax credit or a state Marketplace premium subsidy"
    documentation = (
        "Whether a tax unit that takes up Marketplace coverage gets a positive "
        "federal premium tax credit (assigned_aca_ptc) or a positive state "
        "Marketplace premium subsidy. These are the two subsidies that "
        "enrolls_in_aca_marketplace checks for a tax unit that does not buy a "
        "plan at full price."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s36B/"

    def formula(tax_unit, period, parameters):
        return has_federal_aca_ptc_subsidy(
            tax_unit, period, parameters
        ) | has_state_marketplace_subsidy(tax_unit, period)
